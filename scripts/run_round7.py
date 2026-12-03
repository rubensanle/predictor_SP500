"""Ronda 7: el nowcast asiático a 5, 20 y 60 sesiones (aislada de producción).

Uso:
    python -m scripts.run_round7 --stage tune     # elige variante en las ventanas de ajuste, filtro anidado, congela finalistas
    python -m scripts.run_round7 --stage decide   # regla preregistrada sobre los finalistas congelados
    python -m scripts.run_round7 --stage robustness  # comprobaciones post hoc a 5 sesiones (no deciden nada)

Orden: tune → (anotar la huella en docs/ROUND7_PREREGISTRATION.md, Anexo A) → decide → robustness.
"""
from __future__ import annotations

import argparse
import time

from src.utils.logging_setup import get_logger

log = get_logger("run_round7")


def stage_tune():
    from src.research.r7_nowcast import stage_tune as f
    f()


def stage_decide():
    from src.research.r7_nowcast import stage_decide as f
    f()


def stage_robustness():
    from src.research.r7_nowcast import stage_robustness as f
    f()


STAGES = {"tune": stage_tune, "decide": stage_decide, "robustness": stage_robustness}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=sorted(STAGES))
    a = ap.parse_args()
    t0 = time.time()
    STAGES[a.stage]()
    log.info("Fase %s completada en %.1f min", a.stage, (time.time() - t0) / 60)


if __name__ == "__main__":
    main()
