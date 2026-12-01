"""CLI: reproduce el proyecto completo desde cero.

    1. Descarga completa de todas las fuentes
    2. Limpieza, validación y dataset
    3. Experimentos (ajuste, ablación, backtest final, informes)
    4. Entrenamiento y versionado de producción
    5. Flujo diario (salud + primera predicción registrada)

Uso:
    python -m scripts.bootstrap               # todo
    python -m scripts.bootstrap --skip-experiments   # reutiliza reports/experiments existentes
"""
from __future__ import annotations

import argparse
import subprocess
import sys

STEPS = [
    ("Ingesta completa", ["-m", "scripts.run_ingestion", "--mode", "full"]),
    ("Dataset", ["-m", "scripts.build_dataset"]),
    ("Experimentos", ["-m", "scripts.run_experiments", "--stage", "all"]),
    ("Producción", ["-m", "scripts.train_production"]),
    ("Flujo diario", ["-m", "scripts.run_daily", "--skip-ingestion"]),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--skip-experiments", action="store_true")
    args = ap.parse_args()
    for name, cmd in STEPS:
        if args.skip_experiments and name == "Experimentos":
            continue
        print(f"\n=== {name} ===", flush=True)
        rc = subprocess.call([sys.executable, *cmd])
        if rc != 0:
            print(f"Paso '{name}' terminó con código {rc}; se detiene el bootstrap.")
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
