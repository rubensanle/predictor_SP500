"""Persistencia del asistente: cuentas, conversaciones, memoria, biblioteca, diario y laboratorio.

Por defecto usa SQLite en `data/assistant/assistant.db` (local, nunca se versiona ni se publica: contiene datos
privados de los usuarios). Para un despliegue en la nube con almacenamiento efímero (Streamlit Community Cloud
borra el disco en cada redespliegue) se define `ASSISTANT_DATABASE_URL` con una base Postgres, p. ej.
`postgresql+psycopg2://usuario:clave@host:5432/db`. El mismo código funciona con ambas (SQLAlchemy Core).

Todas las tablas con datos de usuario llevan `account_id`; todas las consultas de los módulos filtran por él.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from functools import lru_cache

from sqlalchemy import (Boolean, Column, Float, ForeignKey, Index, Integer, MetaData, String, Table, Text,
                        create_engine, event)
from sqlalchemy.engine import Engine

from src.utils.config import path

metadata = MetaData()


def now_utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=str, sort_keys=True)


def loads(s, default=None):
    if s is None or s == "":
        return default
    try:
        return json.loads(s)
    except (TypeError, ValueError):
        return default


accounts = Table(
    "accounts", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("username", String(64), nullable=False, unique=True),
    Column("display_name", String(128)),
    Column("password_hash", String(256), nullable=False),
    Column("is_admin", Boolean, nullable=False, default=False),
    Column("created_at", String(32), nullable=False),
    Column("last_login_at", String(32)),
    Column("failed_logins", Integer, nullable=False, default=0),
    Column("locked_until", String(32)),
    Column("profile_json", Text),          # preferencias declaradas (perfil de riesgo, divisa...)
)

conversations = Table(
    "conversations", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("title", String(200), nullable=False),
    Column("created_at", String(32), nullable=False),
    Column("updated_at", String(32), nullable=False),
    Column("archived", Boolean, nullable=False, default=False),
)

messages = Table(
    "messages", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("conversation_id", Integer, ForeignKey("conversations.id", ondelete="CASCADE"), nullable=False),
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
    Column("role", String(16), nullable=False),          # user | assistant
    Column("text", Text, nullable=False),                 # texto visible (lo que se reenvía en turnos futuros)
    Column("meta_json", Text),                            # herramientas usadas, fuentes, artefactos, uso de tokens
    Column("created_at", String(32), nullable=False),
)
Index("ix_messages_conv", messages.c.conversation_id, messages.c.id)

memories = Table(
    "memories", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("kind", String(32), nullable=False),           # perfil | preferencia | objetivo | hecho_personal | nota
    Column("content", Text, nullable=False),
    Column("source_conversation_id", Integer),
    Column("created_at", String(32), nullable=False),
    Column("updated_at", String(32), nullable=False),
    Column("active", Boolean, nullable=False, default=True),
)

artifacts = Table(
    "artifacts", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("kind", String(32), nullable=False),           # simulation | comparison | scenario
    Column("payload_json", Text, nullable=False),
    Column("created_at", String(32), nullable=False),
)

documents = Table(
    "documents", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    # NULL = biblioteca base compartida (principios documentados de inversores); si no, privada de la cuenta.
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), index=True),
    Column("title", String(300), nullable=False),
    Column("source_name", String(200)),
    Column("url", String(1000)),
    Column("author", String(200)),
    Column("published_at", String(32)),
    Column("ingested_at", String(32), nullable=False),
    Column("doc_type", String(32), nullable=False),
    Column("info_class", String(32), nullable=False),
    Column("category", String(32), nullable=False),
    Column("source_reliability", String(16), nullable=False),
    Column("reliability_note", Text),
    Column("related_variables_json", Text),
    Column("model_utility", String(32), nullable=False),
    Column("verification_status", String(32), nullable=False),
    Column("experiment_status", String(32), nullable=False),
    Column("content_hash", String(64), nullable=False),
    Column("near_duplicate_of", Integer),
    Column("contradicts_json", Text),
    Column("summary", Text),
    Column("text", Text, nullable=False),
    Column("tags_json", Text),
    Column("archived", Boolean, nullable=False, default=False),
)
Index("ix_documents_hash", documents.c.account_id, documents.c.content_hash)

chunks = Table(
    "chunks", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("document_id", Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("account_id", Integer, index=True),
    Column("idx", Integer, nullable=False),
    Column("text", Text, nullable=False),
)

decisions = Table(
    "decisions", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("created_at", String(32), nullable=False),
    Column("as_of_date", String(16), nullable=False),     # último cierre conocido al decidir
    Column("asset", String(64), nullable=False),
    Column("amount", Float, nullable=False),
    Column("currency", String(8), nullable=False),
    Column("horizon_sessions", Integer, nullable=False),
    Column("target_date", String(16), nullable=False),
    Column("decision", String(32), nullable=False),
    Column("rationale", Text, nullable=False),
    Column("risks_json", Text),
    Column("sources_json", Text),
    Column("reference_price", Float, nullable=False),
    Column("snapshot_json", Text, nullable=False),        # CONGELADO: predicciones, fiabilidad, contexto al decidir
    Column("snapshot_sha256", String(64), nullable=False),
    Column("simulation_json", Text),
    Column("status", String(16), nullable=False),         # abierta | vencida | revisada
    Column("review_json", Text),
    Column("reviewed_at", String(32)),
)

hypotheses = Table(
    "hypotheses", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("created_at", String(32), nullable=False),
    Column("updated_at", String(32), nullable=False),
    Column("kind", String(16), nullable=False),           # variable | hipotesis | observacion
    Column("title", String(300), nullable=False),
    Column("rationale", Text, nullable=False),
    Column("source_doc_ids_json", Text),
    Column("variable_spec_json", Text),
    Column("data_check_json", Text),
    Column("status", String(32), nullable=False),
    Column("notes", Text),
)

experiments = Table(
    "experiments", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("hypothesis_id", Integer, ForeignKey("hypotheses.id", ondelete="CASCADE"), nullable=False),
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False, index=True),
    Column("created_at", String(32), nullable=False),
    Column("status", String(16), nullable=False),         # en_cola | en_curso | terminado | fallido
    Column("spec_json", Text, nullable=False),
    Column("spec_sha256", String(64), nullable=False),    # especificación congelada antes de ver resultados
    Column("result_json", Text),
    Column("error", Text),
    Column("finished_at", String(32)),
    Column("decision", String(16)),                       # aprobado | rechazado | revertido
    Column("decided_by", String(64)),
    Column("decided_at", String(32)),
)

usage = Table(
    "usage", metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("account_id", Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False),
    Column("day", String(10), nullable=False),
    Column("n_messages", Integer, nullable=False, default=0),
    Column("input_tokens", Integer, nullable=False, default=0),
    Column("output_tokens", Integer, nullable=False, default=0),
    Column("web_searches", Integer, nullable=False, default=0),
)
Index("ix_usage_day", usage.c.account_id, usage.c.day, unique=True)


def database_url() -> str:
    url = os.environ.get("ASSISTANT_DATABASE_URL", "").strip()
    if url:
        return url
    p = path("assistant_db")
    p.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{p.as_posix()}"


def _make_engine(url: str) -> Engine:
    if url.startswith("sqlite"):
        eng = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30})

        @event.listens_for(eng, "connect")
        def _fk_on(dbapi_conn, _rec):  # claves foráneas y borrado en cascada en SQLite
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()
    else:
        eng = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=5)
    metadata.create_all(eng)
    return eng


@lru_cache(maxsize=4)
def get_engine(url: str | None = None) -> Engine:
    return _make_engine(url or database_url())


def reset_engine_cache() -> None:
    get_engine.cache_clear()
