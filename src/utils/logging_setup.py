"""Configuración centralizada de logs (consola + fichero rotativo).

Los logs nunca deben contener secretos: las URLs con api_key se enmascaran.
"""
from __future__ import annotations

import logging
import re
import sys
from logging.handlers import RotatingFileHandler

from src.utils.config import path

_SECRET_RE = re.compile(r"(api_key=)[^&\s]+", re.IGNORECASE)
_CONFIGURED = False


class SecretFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:  # noqa: D401
        if isinstance(record.msg, str):
            record.msg = _SECRET_RE.sub(r"\1***", record.msg)
        if record.args:
            record.args = tuple(_SECRET_RE.sub(r"\1***", a) if isinstance(a, str) else a for a in record.args)
        return True


def mask_secrets(text: str) -> str:
    return _SECRET_RE.sub(r"\1***", text)


def setup_logging(level: int = logging.INFO) -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    for stream in (sys.stdout, sys.stderr):  # consola de Windows: forzar UTF-8
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(name)s | %(message)s")
    root = logging.getLogger()
    root.setLevel(level)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    console.addFilter(SecretFilter())
    root.addHandler(console)
    try:
        log_file = path("logs") / "pipeline.log"
        fh = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=5, encoding="utf-8")
        fh.setFormatter(fmt)
        fh.addFilter(SecretFilter())
        root.addHandler(fh)
    except OSError:  # p. ej. sistema de ficheros de solo lectura en un despliegue
        root.warning("No se pudo crear el fichero de log; se usa solo la consola")
    for noisy in ("urllib3", "yfinance", "peewee", "matplotlib", "shap"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    setup_logging()
    return logging.getLogger(name)
