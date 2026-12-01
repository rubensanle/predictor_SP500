"""Carga de configuración y resolución de rutas del proyecto."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = PROJECT_ROOT / "configs"


def _load_yaml(name: str) -> dict[str, Any]:
    path = CONFIG_DIR / name
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _load_dotenv() -> None:
    """Carga variables de un fichero .env (si existe) sin sobrescribir las ya definidas.

    Implementación mínima para no depender de python-dotenv. Nunca se registran valores.
    """
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


@lru_cache(maxsize=1)
def get_config() -> dict[str, Any]:
    _load_dotenv()
    cfg = _load_yaml("config.yaml")
    # Permite redirigir el almacenamiento (p. ej. volumen persistente en Docker).
    data_root = os.environ.get("SP500_DATA_ROOT")
    if data_root:
        for key, value in cfg["paths"].items():
            if value.startswith("data/"):
                cfg["paths"][key] = str(Path(data_root) / Path(value).relative_to("data"))
    return cfg


@lru_cache(maxsize=1)
def get_sources() -> dict[str, Any]:
    return _load_yaml("sources.yaml")


@lru_cache(maxsize=1)
def get_model_config() -> dict[str, Any]:
    return _load_yaml("models.yaml")


def path(key: str) -> Path:
    """Devuelve la ruta absoluta configurada para `key` (crea el directorio padre)."""
    raw = get_config()["paths"][key]
    p = Path(raw)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    target_dir = p.parent if p.suffix else p
    target_dir.mkdir(parents=True, exist_ok=True)
    return p


def horizons() -> list[int]:
    return list(get_config()["target"]["horizons"])


def seed() -> int:
    return int(get_config()["project"]["seed"])
