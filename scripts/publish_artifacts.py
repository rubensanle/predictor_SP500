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

from src.utils.config import PROJECT_ROOT, get_config
from src.utils.io import read_json, utc_now_str
from src.utils.logging_setup import get_logger

log = get_logger("publish_artifacts")

ARTIFACTS = [
    "data/predictions/predictions.db",
    "data/processed/last_observation.json",
    "reports/metrics_summary.json",
    "reports/risk_summary.json",
    "reports/reliability_summary.json",   # agregados de fiabilidad (sin series diarias)
    "reports/current_regime.json",        # solo etiquetas del régimen actual
    "reports/feature_catalog.json",
    "reports/data_quality.json",
    "reports/monitoring/health.json",
    "models/production.json",
    "models/registry.json",
    "models/selection.json",
]


def _git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=PROJECT_ROOT, capture_output=True, text=True, check=check)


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
        log.info("Sin cambios en los artefactos publicados")
        return 0
    _git("commit", "-m", f"daily: artefactos {utc_now_str()}")
    res = _git("push", "origin", "HEAD", check=False)
    if res.returncode != 0:
        log.error("git push falló: %s", res.stderr.strip()[:300])
        return 1
    log.info("Artefactos publicados (%d ficheros)", len(files))
    return 0


if __name__ == "__main__":
    sys.exit(publish())
