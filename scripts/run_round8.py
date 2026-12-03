"""Ronda 8 (20 y 60 sesiones; aislada de producción): volatilidad a 60 con el protocolo L, frecuencia base a 60 y
nowcast asiático sobre la logística a 20.

Uso:
    python -m scripts.run_round8 --stage tune     # elige variantes en las ventanas de ajuste, filtro, congela finalistas
    python -m scripts.run_round8 --stage decide   # regla preregistrada sobre los finalistas congelados
    python -m scripts.run_round8 --stage posthoc  # comprobaciones post hoc de la línea 1 (no deciden nada)

Orden: tune → (anotar la huella en docs/ROUND8_PREREGISTRATION.md, Anexo A) → decide.
"""
from __future__ import annotations

import argparse
import time

from src.utils.logging_setup import get_logger

log = get_logger("run_round8")


def stage_tune():
    from src.research.r8 import stage_tune as f
    f()


def stage_decide():
    from src.research.r8 import stage_decide as f
    f()


def stage_posthoc():
    from src.research.r8 import stage_posthoc as f
    f()


STAGES = {"tune": stage_tune, "decide": stage_decide, "posthoc": stage_posthoc}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=sorted(STAGES))
    a = ap.parse_args()
    t0 = time.time()
    STAGES[a.stage]()
    log.info("Fase %s completada en %.1f min", a.stage, (time.time() - t0) / 60)


if __name__ == "__main__":
    main()
