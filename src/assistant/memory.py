"""Memoria de cada cuenta: conversaciones (corto plazo) y recuerdos persistentes (largo plazo).

Tres procesos distintos que el asistente NO mezcla (requisito 2.2.7):
- recordar: un dato personal o preferencia del usuario se guarda aquí (`memories`), solo para su cuenta;
- incorporar a la biblioteca: documentos, datos e hipótesis van a `src/knowledge` con su clasificación;
- modificar el modelo: solo mediante un experimento del laboratorio y la aprobación explícita del usuario.

Todas las funciones exigen `account_id` y filtran por él: una cuenta nunca ve datos de otra.
"""
from __future__ import annotations

from sqlalchemy import and_, delete, desc, func, insert, select, update

from src.assistant import db

MEMORY_KINDS = ("perfil", "preferencia", "objetivo", "hecho_personal", "nota")


class NotFound(LookupError):
    pass


# ----------------------------------------------------------------------------------------------- conversaciones
def create_conversation(account_id: int, title: str = "Nueva conversación", engine=None) -> int:
    eng = engine or db.get_engine()
    ts = db.now_utc()
    with eng.begin() as c:
        res = c.execute(insert(db.conversations).values(account_id=account_id, title=title[:200] or "Conversación",
                                                       created_at=ts, updated_at=ts, archived=False))
        return int(res.inserted_primary_key[0])


def list_conversations(account_id: int, include_archived: bool = False, engine=None) -> list[dict]:
    eng = engine or db.get_engine()
    q = select(db.conversations).where(db.conversations.c.account_id == account_id)
    if not include_archived:
        q = q.where(db.conversations.c.archived.is_(False))
    with eng.connect() as c:
        rows = c.execute(q.order_by(desc(db.conversations.c.updated_at), desc(db.conversations.c.id))).fetchall()
    return [dict(r._mapping) for r in rows]


def _own_conversation(c, account_id: int, conversation_id: int):
    row = c.execute(select(db.conversations).where(and_(db.conversations.c.id == conversation_id,
                                                        db.conversations.c.account_id == account_id))).first()
    if row is None:
        raise NotFound("Conversación no encontrada")
    return row


def rename_conversation(account_id: int, conversation_id: int, title: str, engine=None) -> None:
    eng = engine or db.get_engine()
    with eng.begin() as c:
        _own_conversation(c, account_id, conversation_id)
        c.execute(update(db.conversations).where(db.conversations.c.id == conversation_id).values(
            title=(title or "Conversación")[:200]))


def delete_conversation(account_id: int, conversation_id: int, engine=None) -> None:
    eng = engine or db.get_engine()
    with eng.begin() as c:
        _own_conversation(c, account_id, conversation_id)
        c.execute(delete(db.messages).where(db.messages.c.conversation_id == conversation_id))
        c.execute(delete(db.conversations).where(db.conversations.c.id == conversation_id))


def add_message(account_id: int, conversation_id: int, role: str, text: str, meta: dict | None = None,
                engine=None) -> int:
    if role not in ("user", "assistant"):
        raise ValueError("role debe ser user o assistant")
    eng = engine or db.get_engine()
    ts = db.now_utc()
    with eng.begin() as c:
        _own_conversation(c, account_id, conversation_id)
        res = c.execute(insert(db.messages).values(conversation_id=conversation_id, account_id=account_id, role=role,
                                                  text=text or "", meta_json=db.dumps(meta or {}), created_at=ts))
        c.execute(update(db.conversations).where(db.conversations.c.id == conversation_id).values(updated_at=ts))
        return int(res.inserted_primary_key[0])


def get_messages(account_id: int, conversation_id: int, engine=None) -> list[dict]:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        _own_conversation(c, account_id, conversation_id)
        rows = c.execute(select(db.messages).where(db.messages.c.conversation_id == conversation_id)
                         .order_by(db.messages.c.id)).fetchall()
    out = []
    for r in rows:
        d = dict(r._mapping)
        d["meta"] = db.loads(d.pop("meta_json"), {}) or {}
        out.append(d)
    return out


def history_for_model(account_id: int, conversation_id: int, max_messages: int = 24, engine=None) -> list[dict]:
    """Turnos previos como texto visible (sin bloques de herramientas ni de razonamiento).

    Se reenvía solo el texto final de cada turno: las cifras de turnos anteriores ya están en ese texto y, si hacen
    falta datos actuales, el asistente vuelve a consultar las herramientas. La lista empieza siempre por `user` y
    alterna roles (los mensajes consecutivos del mismo rol se combinan).
    """
    msgs = [m for m in get_messages(account_id, conversation_id, engine=engine) if m["text"].strip()]
    msgs = msgs[-max_messages:]
    while msgs and msgs[0]["role"] != "user":
        msgs = msgs[1:]
    out: list[dict] = []
    for m in msgs:
        if out and out[-1]["role"] == m["role"]:
            out[-1]["content"] += "\n\n" + m["text"]
        else:
            out.append({"role": m["role"], "content": m["text"]})
    return out


# ------------------------------------------------------------------------------------------------- recuerdos
def remember(account_id: int, kind: str, content: str, source_conversation_id: int | None = None,
             engine=None) -> dict:
    """Guarda un recuerdo. Si ya existe uno igual (mismo tipo y texto normalizado) no lo duplica."""
    if kind not in MEMORY_KINDS:
        raise ValueError(f"Tipo de recuerdo no válido: {kind}. Opciones: {', '.join(MEMORY_KINDS)}")
    content = " ".join((content or "").split())
    if not content:
        raise ValueError("Recuerdo vacío")
    if len(content) > 1000:
        raise ValueError("Recuerdo demasiado largo (máx. 1000 caracteres): resúmelo")
    eng = engine or db.get_engine()
    ts = db.now_utc()
    with eng.begin() as c:
        dup = c.execute(select(db.memories.c.id).where(and_(
            db.memories.c.account_id == account_id, db.memories.c.kind == kind, db.memories.c.active.is_(True),
            func.lower(db.memories.c.content) == content.lower()))).first()
        if dup:
            return {"id": int(dup.id), "created": False}
        res = c.execute(insert(db.memories).values(account_id=account_id, kind=kind, content=content,
                                                  source_conversation_id=source_conversation_id, created_at=ts,
                                                  updated_at=ts, active=True))
        return {"id": int(res.inserted_primary_key[0]), "created": True}


def list_memories(account_id: int, engine=None) -> list[dict]:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        rows = c.execute(select(db.memories).where(and_(db.memories.c.account_id == account_id,
                                                        db.memories.c.active.is_(True)))
                         .order_by(db.memories.c.id)).fetchall()
    return [dict(r._mapping) for r in rows]


def forget(account_id: int, memory_id: int, engine=None) -> bool:
    eng = engine or db.get_engine()
    with eng.begin() as c:
        res = c.execute(update(db.memories).where(and_(db.memories.c.id == memory_id,
                                                       db.memories.c.account_id == account_id))
                        .values(active=False, updated_at=db.now_utc()))
        return res.rowcount > 0


def memory_context(account_id: int, engine=None) -> str:
    """Bloque de texto con los recuerdos de la cuenta para el contexto del asistente."""
    mems = list_memories(account_id, engine=engine)
    if not mems:
        return "No hay recuerdos guardados de este usuario."
    lines = [f"- [{m['kind']}] {m['content']} (guardado {m['created_at'][:10]}, id {m['id']})" for m in mems]
    return "\n".join(lines)


# ------------------------------------------------------------------------------------------------ artefactos
def save_artifact(account_id: int, kind: str, payload: dict, engine=None) -> int:
    eng = engine or db.get_engine()
    with eng.begin() as c:
        res = c.execute(insert(db.artifacts).values(account_id=account_id, kind=kind, payload_json=db.dumps(payload),
                                                   created_at=db.now_utc()))
        return int(res.inserted_primary_key[0])


def get_artifact(account_id: int, artifact_id: int, engine=None) -> dict | None:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        row = c.execute(select(db.artifacts).where(and_(db.artifacts.c.id == artifact_id,
                                                        db.artifacts.c.account_id == account_id))).first()
    if row is None:
        return None
    return {"id": row.id, "kind": row.kind, "created_at": row.created_at, "payload": db.loads(row.payload_json, {})}


# ------------------------------------------------------------------------------------------------ uso y límites
def record_usage(account_id: int, input_tokens: int = 0, output_tokens: int = 0, web_searches: int = 0,
                 messages: int = 1, engine=None) -> None:
    eng = engine or db.get_engine()
    day = db.now_utc()[:10]
    with eng.begin() as c:
        row = c.execute(select(db.usage).where(and_(db.usage.c.account_id == account_id,
                                                    db.usage.c.day == day))).first()
        if row is None:
            c.execute(insert(db.usage).values(account_id=account_id, day=day, n_messages=messages,
                                              input_tokens=input_tokens, output_tokens=output_tokens,
                                              web_searches=web_searches))
        else:
            c.execute(update(db.usage).where(db.usage.c.id == row.id).values(
                n_messages=row.n_messages + messages, input_tokens=row.input_tokens + input_tokens,
                output_tokens=row.output_tokens + output_tokens, web_searches=row.web_searches + web_searches))


def usage_today(account_id: int | None = None, engine=None) -> dict:
    eng = engine or db.get_engine()
    day = db.now_utc()[:10]
    q = select(func.coalesce(func.sum(db.usage.c.n_messages), 0), func.coalesce(func.sum(db.usage.c.input_tokens), 0),
               func.coalesce(func.sum(db.usage.c.output_tokens), 0)).where(db.usage.c.day == day)
    if account_id is not None:
        q = q.where(db.usage.c.account_id == account_id)
    with eng.connect() as c:
        n, i, o = c.execute(q).first()
    return {"messages": int(n), "input_tokens": int(i), "output_tokens": int(o)}
