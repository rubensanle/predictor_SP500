"""Publica en el repositorio remoto SOLO los artefactos derivados que necesita la app desplegada.

Se usa en el despliegue de Streamlit Community Cloud: el cálculo se hace en local (con la clave de FRED en
.env) y la app en la nube solo lee estos ficheros. El repositorio es PÚBLICO: nunca se publican datos brutos
ni series históricas de los proveedores (cierres, VIX, retornos diarios del backtest), solo resultados propios
(predicciones registradas, métricas agregadas, salud y metadatos del modelo).

Requiere: remoto `origin` configurado y SP500_PUBLISH=1 en el entorno o en .env.
Uso:
    python -m scripts.publish_artifacts
"""
from __future__ import annotations

import os
import subprocess
import sys
import time

from src.utils.config import PROJECT_ROOT, get_config
from src.utils.io import read_json, utc_now_str
from src.utils.logging_setup import get_logger

log = get_logger("publish_artifacts")

# Al salir de la suspensión la red puede tardar o cortarse unos minutos: se reintenta el push con esperas de
# 30 s, 1, 2 y 4 min (unos 7,5 min en total, dentro del límite de 1 h de la tarea programada).
PUSH_ATTEMPTS = 5
PUSH_WAIT_S = 30

ARTIFACTS = [
    "data/predictions/predictions.db",
    "data/processed/last_observation.json",
    "reports/metrics_summary.json",
    "reports/risk_summary.json",
    "reports/reliability_summary.json",   # agregados de fiabilidad (sin series diarias)
    "reports/current_regime.json",        # solo etiquetas del régimen actual
    "reports/assistant/reliability.json", # categorías de fiabilidad (agregados, sin series diarias)
    "reports/assistant/market_model.json",  # parámetros derivados del simulador (sin series diarias)
    "reports/feature_catalog.json",
    "reports/data_quality.json",
    "reports/monitoring/health.json",
    "models/production.json",
    "models/registry.json",
    "models/selection.json",
    "models/adopted.json",                # ajustes del laboratorio aprobados (coeficientes, sin datos)
    # Informes de calidad y de variables: se regeneran en cada ejecución (solo estadísticas agregadas).
    "docs/DATA_QUALITY_REPORT.md",
    "docs/FEATURES_DOCUMENTATION.md",
]


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    """Ejecuta git sin consola ni interacción.

    Desde la tarea programada (pythonw.exe, sin consola) Windows crearía una consola nueva para git y el proceso
    terminaba con 0xC000013A a mitad del commit: se lanza con CREATE_NO_WINDOW, sin stdin y sin prompts.
    """
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True, check=check,
                          stdin=subprocess.DEVNULL, env=env, creationflags=flags)


def publish() -> int:
    get_config()  # carga .env
    if os.environ.get("SP500_PUBLISH", "0") != "1":
        log.info("SP500_PUBLISH != 1: no se publica nada")
        return 0
    if _git("remote", check=False).stdout.strip() == "":
        log.warning("No hay remoto configurado: no se publica")
        return 0
    prod = read_json(PROJECT_ROOT / "models" / "production.json", {})
    files = list(ARTIFACTS)
    if prod.get("version"):
        files.append(f"models/{prod['version']}/metadata.json")
    files = [f for f in files if (PROJECT_ROOT / f).exists()]
    _git("add", "-f", *files)
    if _git("diff", "--cached", "--quiet", check=False).returncode == 0:
        if not _ahead_of_remote():
            log.info("Sin cambios en los artefactos publicados")
            return 0
        log.info("Sin cambios nuevos, pero hay commits sin subir de una publicación anterior")
    else:
        res = _git("commit", "-m", f"daily: artefactos {utc_now_str()}", check=False)
        if res.returncode != 0:
            log.error("git commit falló (código %s): %s", res.returncode, (res.stderr or res.stdout).strip()[:300])
            return 1
    if not _push():
        return 1
    log.info("Artefactos publicados (%d ficheros)", len(files))
    return 0


def _ahead_of_remote() -> bool:
    """True si hay commits locales sin subir (p. ej. de un push que falló). Ante la duda, se intenta subir."""
    res = _git("rev-list", "--count", "@{u}..HEAD", check=False)
    return res.returncode != 0 or res.stdout.strip() not in ("", "0")


def _push() -> bool:
    for attempt in range(1, PUSH_ATTEMPTS + 1):
        res = _git("push", "origin", "HEAD", check=False)
        if res.returncode == 0:
            return True
        err = res.stderr.strip()[:300]
        if attempt == PUSH_ATTEMPTS:
            log.error("git push falló tras %d intentos: %s. El commit queda en local y se subirá en la próxima "
                      "publicación.", PUSH_ATTEMPTS, err)
            return False
        wait = PUSH_WAIT_S * 2 ** (attempt - 1)
        log.warning("git push falló (intento %d/%d), reintento en %d s: %s", attempt, PUSH_ATTEMPTS, wait, err)
        time.sleep(wait)
    return False


if __name__ == "__main__":
    sys.exit(publish())
