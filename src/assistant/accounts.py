"""Cuentas de usuario: registro, autenticación, bloqueo por intentos fallidos, exportación y borrado.

Las contraseñas se guardan con scrypt (biblioteca estándar, sal aleatoria de 16 bytes por cuenta); nunca en claro ni
en registros. La memoria del asistente, la biblioteca privada, el diario y los experimentos cuelgan de la cuenta y se
borran en cascada con ella.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, insert, select, update

from src.assistant import db
from src.utils.config import get_config

USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,32}$")
_SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1, "dklen": 64}


class AccountError(ValueError):
    """Error de cuenta con mensaje apto para mostrar al usuario."""


@dataclass(frozen=True)
class Account:
    id: int
    username: str
    display_name: str
    is_admin: bool


def _cfg() -> dict:
    return get_config().get("assistant", {})


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, **_SCRYPT)
    return "scrypt${n}${r}${p}${salt}${dk}".format(
        n=_SCRYPT["n"], r=_SCRYPT["r"], p=_SCRYPT["p"],
        salt=base64.b64encode(salt).decode(), dk=base64.b64encode(dk).decode())


def verify_password(password: str, stored: str) -> bool:
    try:
        algo, n, r, p, salt_b64, dk_b64 = stored.split("$")
        if algo != "scrypt":
            return False
        salt, expected = base64.b64decode(salt_b64), base64.b64decode(dk_b64)
        dk = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=int(n), r=int(r), p=int(p), dklen=len(expected))
        return hmac.compare_digest(dk, expected)
    except (ValueError, TypeError):
        return False


def _admins() -> set[str]:
    return {u.strip().lower() for u in os.environ.get("ASSISTANT_ADMIN_USERS", "").split(",") if u.strip()}


def _row_to_account(row) -> Account:
    is_admin = bool(row.is_admin) or row.username.lower() in _admins()
    return Account(id=row.id, username=row.username, display_name=row.display_name or row.username,
                   is_admin=is_admin)


def validate_new_credentials(username: str, password: str) -> None:
    if not USERNAME_RE.match(username or ""):
        raise AccountError("El usuario debe tener entre 3 y 32 caracteres: letras, números, '.', '_' o '-'.")
    min_len = int(_cfg().get("min_password_length", 10))
    if len(password or "") < min_len:
        raise AccountError(f"La contraseña debe tener al menos {min_len} caracteres.")
    if password.lower() == username.lower():
        raise AccountError("La contraseña no puede ser igual al usuario.")


def registration_mode() -> str:
    return str(_cfg().get("registration", "open"))


def register(username: str, password: str, display_name: str | None = None, invite_code: str | None = None,
             engine=None) -> Account:
    eng = engine or db.get_engine()
    username = (username or "").strip()
    validate_new_credentials(username, password)
    if registration_mode() == "invite":
        expected = os.environ.get("ASSISTANT_INVITE_CODE", "")
        if not expected or not hmac.compare_digest((invite_code or "").encode(), expected.encode()):
            raise AccountError("El registro requiere un código de invitación válido.")
    with eng.begin() as c:
        exists = c.execute(select(db.accounts.c.id).where(func.lower(db.accounts.c.username) == username.lower()))
        if exists.first():
            raise AccountError("Ese nombre de usuario ya existe.")
        res = c.execute(insert(db.accounts).values(
            username=username, display_name=(display_name or username).strip()[:128],
            password_hash=hash_password(password), is_admin=False, created_at=db.now_utc(), failed_logins=0))
        aid = res.inserted_primary_key[0]
        row = c.execute(select(db.accounts).where(db.accounts.c.id == aid)).first()
    return _row_to_account(row)


def authenticate(username: str, password: str, engine=None) -> Account:
    """Devuelve la cuenta si las credenciales son correctas. Mensaje genérico ante usuario o clave erróneos."""
    eng = engine or db.get_engine()
    cfg = _cfg()
    generic = AccountError("Usuario o contraseña incorrectos.")
    # Los errores se lanzan FUERA de la transacción: si se lanzaran dentro, el contador de fallos se desharía.
    error: AccountError | None = None
    with eng.begin() as c:
        row = c.execute(select(db.accounts).where(
            func.lower(db.accounts.c.username) == (username or "").strip().lower())).first()
        now = datetime.now(timezone.utc)
        if row is None:
            verify_password(password or "", hash_password("x" * 12))  # tiempo similar exista o no la cuenta
            error = generic
        elif row.locked_until and datetime.fromisoformat(row.locked_until.replace("Z", "+00:00")) > now:
            error = AccountError("Cuenta bloqueada temporalmente por intentos fallidos. Inténtalo más tarde.")
        elif not verify_password(password or "", row.password_hash):
            fails = int(row.failed_logins or 0) + 1
            values = {"failed_logins": fails}
            if fails >= int(cfg.get("max_failed_logins", 5)):
                until = now + timedelta(minutes=int(cfg.get("lockout_minutes", 15)))
                values = {"failed_logins": 0, "locked_until": until.strftime("%Y-%m-%dT%H:%M:%SZ")}
            c.execute(update(db.accounts).where(db.accounts.c.id == row.id).values(**values))
            error = generic
        else:
            c.execute(update(db.accounts).where(db.accounts.c.id == row.id).values(
                failed_logins=0, locked_until=None, last_login_at=db.now_utc()))
    if error is not None:
        raise error
    return _row_to_account(row)


def get_account(account_id: int, engine=None) -> Account | None:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        row = c.execute(select(db.accounts).where(db.accounts.c.id == account_id)).first()
    return _row_to_account(row) if row else None


def change_password(account_id: int, old_password: str, new_password: str, engine=None) -> None:
    eng = engine or db.get_engine()
    with eng.begin() as c:
        row = c.execute(select(db.accounts).where(db.accounts.c.id == account_id)).first()
        if row is None or not verify_password(old_password, row.password_hash):
            raise AccountError("La contraseña actual no es correcta.")
        validate_new_credentials(row.username, new_password)
        c.execute(update(db.accounts).where(db.accounts.c.id == account_id).values(
            password_hash=hash_password(new_password)))


def get_profile(account_id: int, engine=None) -> dict:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        v = c.execute(select(db.accounts.c.profile_json).where(db.accounts.c.id == account_id)).scalar()
    return db.loads(v, {}) or {}


def set_profile(account_id: int, profile: dict, engine=None) -> None:
    eng = engine or db.get_engine()
    with eng.begin() as c:
        c.execute(update(db.accounts).where(db.accounts.c.id == account_id).values(profile_json=db.dumps(profile)))


_USER_TABLES = ("usage", "experiments", "hypotheses", "decisions", "chunks", "documents", "artifacts", "memories",
                "messages", "conversations")


def export_account(account_id: int, engine=None) -> dict:
    """Todos los datos de la cuenta (derecho de acceso). Excluye el hash de la contraseña."""
    eng = engine or db.get_engine()
    out = {"exported_at_utc": db.now_utc()}
    with eng.connect() as c:
        acc = c.execute(select(db.accounts).where(db.accounts.c.id == account_id)).first()
        if acc is None:
            raise AccountError("La cuenta no existe.")
        a = dict(acc._mapping)
        a.pop("password_hash", None)
        out["account"] = a
        for name in reversed(_USER_TABLES):
            t = db.metadata.tables[name]
            rows = c.execute(select(t).where(t.c.account_id == account_id)).fetchall()
            out[name] = [dict(r._mapping) for r in rows]
    return out


def delete_account(account_id: int, password: str, engine=None) -> None:
    """Borra la cuenta y TODOS sus datos (también en motores sin borrado en cascada)."""
    eng = engine or db.get_engine()
    with eng.begin() as c:
        row = c.execute(select(db.accounts).where(db.accounts.c.id == account_id)).first()
        if row is None or not verify_password(password, row.password_hash):
            raise AccountError("La contraseña no es correcta.")
        for name in _USER_TABLES:
            t = db.metadata.tables[name]
            c.execute(delete(t).where(t.c.account_id == account_id))
        c.execute(delete(db.accounts).where(db.accounts.c.id == account_id))
