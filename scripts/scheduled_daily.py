"""Punto de entrada de la tarea programada: flujo diario + publicación de artefactos (si está activada).

Uso:
    python -m scripts.scheduled_daily
"""
from __future__ import annotations

import sys
from pathlib import Path

# Con pythonw.exe (tarea programada sin ventana) no hay consola: stdout/stderr son None y cualquier print
# fallaría. Se redirigen a un fichero de log.
if sys.stdout is None or sys.stderr is None:
    _log = Path(__file__).resolve().parents[1] / "logs" / "scheduled_daily.out"
    _log.parent.mkdir(parents=True, exist_ok=True)
    _fh = open(_log, "a", encoding="utf-8", buffering=1)  # noqa: SIM115 - abierto durante todo el proceso
    sys.stdout = sys.stdout or _fh
    sys.stderr = sys.stderr or _fh

from scripts import publish_artifacts, run_daily  # noqa: E402


def main() -> int:
    rc = run_daily.main()
    # Se publica incluso si el flujo falló parcialmente: la app debe reflejar el estado (salud/avisos).
    rc_pub = publish_artifacts.publish()
    return rc or rc_pub


if __name__ == "__main__":
    sys.argv = sys.argv[:1]  # run_daily usa argparse: la tarea no pasa argumentos
    sys.exit(main())
