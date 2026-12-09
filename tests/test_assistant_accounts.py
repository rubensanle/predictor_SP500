"""Cuentas y memoria por cuenta del asistente (SQLite temporal, sin red)."""
from __future__ import annotations

import pytest

from src.assistant import accounts, db, memory
from src.assistant.accounts import AccountError

PW = "clave-segura-123"


@pytest.fixture()
def eng(tmp_path):
    e = db.get_engine(f"sqlite:///{(tmp_path / 'a.db').as_posix()}")
    yield e
    e.dispose()


def test_password_hash_roundtrip():
    h = accounts.hash_password(PW)
    assert h.startswith("scrypt$") and PW not in h
    assert accounts.verify_password(PW, h)
    assert not accounts.verify_password(PW + "x", h)
    assert not accounts.verify_password(PW, "basura")
    assert accounts.hash_password(PW) != h  # sal distinta en cada hash


def test_register_and_authenticate(eng):
    a = accounts.register("Ana_1", PW, display_name="Ana", engine=eng)
    assert a.username == "Ana_1" and a.display_name == "Ana" and not a.is_admin
    assert accounts.authenticate("ana_1", PW, engine=eng).id == a.id  # sin distinguir mayúsculas
    with pytest.raises(AccountError, match="incorrectos"):
        accounts.authenticate("ana_1", "otra-clave-larga", engine=eng)
    with pytest.raises(AccountError, match="incorrectos"):
        accounts.authenticate("nadie", PW, engine=eng)  # mismo mensaje: no revela si el usuario existe


@pytest.mark.parametrize("user,pw", [("ab", PW), ("con espacio", PW), ("bob", "corta"), ("bobbybobby", "BobbyBobby")])
def test_register_rejects_bad_credentials(eng, user, pw):
    with pytest.raises(AccountError):
        accounts.register(user, pw, engine=eng)


def test_duplicate_username_case_insensitive(eng):
    accounts.register("carlos", PW, engine=eng)
    with pytest.raises(AccountError, match="ya existe"):
        accounts.register("Carlos", PW, engine=eng)


def test_lockout_after_failed_logins(eng):
    accounts.register("dora", PW, engine=eng)
    for _ in range(5):
        with pytest.raises(AccountError, match="incorrectos"):
            accounts.authenticate("dora", "mala-clave-000", engine=eng)
    with pytest.raises(AccountError, match="bloqueada"):
        accounts.authenticate("dora", PW, engine=eng)  # incluso con la clave buena durante el bloqueo


def test_invite_mode(eng, monkeypatch):
    monkeypatch.setattr(accounts, "_cfg", lambda: {"registration": "invite", "min_password_length": 10})
    monkeypatch.delenv("ASSISTANT_INVITE_CODE", raising=False)
    with pytest.raises(AccountError, match="invitación"):
        accounts.register("eva", PW, invite_code="lo-que-sea", engine=eng)  # sin código configurado: cerrado
    monkeypatch.setenv("ASSISTANT_INVITE_CODE", "codigo-123")
    with pytest.raises(AccountError, match="invitación"):
        accounts.register("eva", PW, invite_code="otro", engine=eng)
    assert accounts.register("eva", PW, invite_code="codigo-123", engine=eng).username == "eva"


def test_admin_from_env(eng, monkeypatch):
    a = accounts.register("root_user", PW, engine=eng)
    assert not a.is_admin
    monkeypatch.setenv("ASSISTANT_ADMIN_USERS", "otro, ROOT_USER")
    assert accounts.get_account(a.id, engine=eng).is_admin


def test_change_password(eng):
    a = accounts.register("fede", PW, engine=eng)
    with pytest.raises(AccountError):
        accounts.change_password(a.id, "no-es-la-clave", "nueva-clave-456", engine=eng)
    accounts.change_password(a.id, PW, "nueva-clave-456", engine=eng)
    assert accounts.authenticate("fede", "nueva-clave-456", engine=eng).id == a.id


def test_memory_isolated_between_accounts(eng):
    a = accounts.register("usuario_a", PW, engine=eng)
    b = accounts.register("usuario_b", PW, engine=eng)
    ca = memory.create_conversation(a.id, "Plan de A", engine=eng)
    memory.add_message(a.id, ca, "user", "Tengo 10.000 € y horizonte de 5 años", engine=eng)
    memory.add_message(a.id, ca, "assistant", "Entendido.", meta={"tools": []}, engine=eng)
    memory.remember(a.id, "perfil", "Horizonte de inversión: 5 años", source_conversation_id=ca, engine=eng)

    assert [c["id"] for c in memory.list_conversations(a.id, engine=eng)] == [ca]
    assert memory.list_conversations(b.id, engine=eng) == []
    assert memory.list_memories(b.id, engine=eng) == []
    assert "No hay recuerdos" in memory.memory_context(b.id, engine=eng)
    assert "5 años" in memory.memory_context(a.id, engine=eng)
    # B no puede leer, escribir, renombrar ni borrar la conversación de A
    for call in (lambda: memory.get_messages(b.id, ca, engine=eng),
                 lambda: memory.add_message(b.id, ca, "user", "hola", engine=eng),
                 lambda: memory.rename_conversation(b.id, ca, "x", engine=eng),
                 lambda: memory.delete_conversation(b.id, ca, engine=eng)):
        with pytest.raises(memory.NotFound):
            call()
    mem_id = memory.list_memories(a.id, engine=eng)[0]["id"]
    assert memory.forget(b.id, mem_id, engine=eng) is False
    assert len(memory.list_memories(a.id, engine=eng)) == 1
    art = memory.save_artifact(a.id, "simulation", {"p50": 1.0}, engine=eng)
    assert memory.get_artifact(b.id, art, engine=eng) is None
    assert memory.get_artifact(a.id, art, engine=eng)["payload"] == {"p50": 1.0}


def test_history_for_model_alternates_and_trims(eng):
    a = accounts.register("hist_user", PW, engine=eng)
    c = memory.create_conversation(a.id, engine=eng)
    memory.add_message(a.id, c, "assistant", "mensaje huérfano inicial", engine=eng)
    for i in range(3):
        memory.add_message(a.id, c, "user", f"pregunta {i}", engine=eng)
        memory.add_message(a.id, c, "assistant", f"respuesta {i}", engine=eng)
    memory.add_message(a.id, c, "user", "otra más", engine=eng)
    memory.add_message(a.id, c, "user", "y otra", engine=eng)
    h = memory.history_for_model(a.id, c, max_messages=24, engine=eng)
    assert h[0]["role"] == "user" and h[0]["content"] == "pregunta 0"
    assert all(x["role"] != y["role"] for x, y in zip(h, h[1:]))
    assert h[-1] == {"role": "user", "content": "otra más\n\ny otra"}
    short = memory.history_for_model(a.id, c, max_messages=3, engine=eng)
    assert short[0]["role"] == "user" and len(short) <= 3


def test_remember_dedup_validation_and_forget(eng):
    a = accounts.register("mem_user", PW, engine=eng)
    r1 = memory.remember(a.id, "preferencia", "Prefiere  respuestas   breves", engine=eng)
    r2 = memory.remember(a.id, "preferencia", "prefiere respuestas breves", engine=eng)
    assert r1["created"] and not r2["created"] and r1["id"] == r2["id"]
    with pytest.raises(ValueError):
        memory.remember(a.id, "contraseña", "x", engine=eng)
    with pytest.raises(ValueError):
        memory.remember(a.id, "nota", "   ", engine=eng)
    assert memory.forget(a.id, r1["id"], engine=eng)
    assert memory.list_memories(a.id, engine=eng) == []


def test_usage_tracking(eng):
    a = accounts.register("uso_user", PW, engine=eng)
    b = accounts.register("uso_user2", PW, engine=eng)
    memory.record_usage(a.id, input_tokens=100, output_tokens=50, engine=eng)
    memory.record_usage(a.id, input_tokens=10, output_tokens=5, engine=eng)
    memory.record_usage(b.id, input_tokens=1, output_tokens=1, engine=eng)
    assert memory.usage_today(a.id, engine=eng) == {"messages": 2, "input_tokens": 110, "output_tokens": 55}
    assert memory.usage_today(engine=eng)["output_tokens"] == 56


def test_export_and_delete_account(eng):
    a = accounts.register("borrar_user", PW, engine=eng)
    b = accounts.register("quedar_user", PW, engine=eng)
    c = memory.create_conversation(a.id, engine=eng)
    memory.add_message(a.id, c, "user", "hola", engine=eng)
    memory.remember(a.id, "nota", "dato", engine=eng)
    memory.record_usage(a.id, engine=eng)
    cb = memory.create_conversation(b.id, engine=eng)
    memory.remember(b.id, "nota", "dato de B", engine=eng)

    exp = accounts.export_account(a.id, engine=eng)
    assert "password_hash" not in exp["account"]
    assert len(exp["messages"]) == 1 and len(exp["memories"]) == 1 and len(exp["usage"]) == 1

    with pytest.raises(AccountError):
        accounts.delete_account(a.id, "clave-erronea-1", engine=eng)
    accounts.delete_account(a.id, PW, engine=eng)
    assert accounts.get_account(a.id, engine=eng) is None
    with eng.connect() as conn:
        for name in accounts._USER_TABLES:
            t = db.metadata.tables[name]
            assert conn.execute(t.select().where(t.c.account_id == a.id)).fetchall() == []
    assert [x["id"] for x in memory.list_conversations(b.id, engine=eng)] == [cb]
    assert len(memory.list_memories(b.id, engine=eng)) == 1
