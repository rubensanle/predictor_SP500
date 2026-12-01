"""Punto de entrada de la tarea programada: flujo diario + publicación de artefactos (si está activada).

Uso:
    python -m scripts.scheduled_daily
"""
from __future__ import annotations

import sys

from scripts import publish_artifacts, run_daily


def main() -> int:
    rc = run_daily.main()
    # Se publica incluso si el flujo falló parcialmente: la app debe reflejar el estado (salud/avisos).
    rc_pub = publish_artifacts.publish()
    return rc or rc_pub


if __name__ == "__main__":
    sys.argv = sys.argv[:1]  # run_daily usa argparse: la tarea no pasa argumentos
    sys.exit(main())
