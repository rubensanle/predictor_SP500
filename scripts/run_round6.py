"""Ronda 6: ejecución por fases de la investigación (aislada de producción).

Uso:
    python -m scripts.run_round6 --stage audit      # A: AUC 60 · C: modelos casi constantes
    python -m scripts.run_round6 --stage pit        # auditoría point-in-time: cambios de base en ALFRED
    python -m scripts.run_round6 --stage calib_tune # B: calibración (resumen solo de las ventanas de ajuste)
    python -m scripts.run_round6 --stage calib_eval # B: ventanas de decisión y test (tras congelar la elección)
    python -m scripts.run_round6 --stage tune       # fases 2-3: ajuste de candidatos y objetivos; congela finalistas
    python -m scripts.run_round6 --stage lines_tune # líneas 2, 3, 5 y 6 en ventanas de ajuste (+ H6-P1)
    python -m scripts.run_round6 --stage decide     # regla preregistrada sobre los finalistas congelados
    python -m scripts.run_round6 --stage lines_eval # indicadores de confianza, Mondrian, regímenes de producción
    python -m scripts.run_round6 --stage posthoc    # diagnósticos post hoc: días extremos, objetivos solo-volatilidad, métricas
    python -m scripts.run_round6 --stage figures    # figuras de docs/figures/round6/
    python -m scripts.run_round6 --stage tracker    # registra las líneas 2-6 y vuelca docs/ROUND6_EXPERIMENT_TRACKER.csv

Orden: audit → pit → calib_tune → calib_eval → tune → lines_tune → decide → lines_eval → posthoc → figures → tracker.
"""
from __future__ import annotations

import argparse
import time

from src.utils.logging_setup import get_logger

log = get_logger("run_round6")


def stage_audit():
    from src.research.r6_audit import auc_forensic
    from src.research.r6_common import load_data
    from src.research.r6_diag import near_constant_diag
    data = load_data()
    auc_forensic(data, 60)
    near_constant_diag(data)


def stage_pit():
    from src.research.r6_common import load_data
    from src.research.r6_pit_fix import stage_pit_audit
    stage_pit_audit(load_data())


def stage_calib_tune():
    from src.research.r6_calib import stage_calib_tune as f
    f()


def stage_calib_eval():
    from src.research.r6_calib import stage_calib_eval as f
    f()


def stage_tune():
    from src.research.r6_phase import stage_tune as f
    f()


def stage_lines_tune():
    from src.research.r6_lines import stage_lines_tune as f
    from src.research.r6_models import load_r6_data
    f(load_r6_data())


def stage_decide():
    from src.research.r6_decide import stage_decide as f
    f()


def stage_lines_eval():
    from src.research.r6_lines import stage_lines_eval as f
    from src.research.r6_models import load_r6_data
    f(load_r6_data())


def stage_posthoc():
    from src.research.r6_log import alt_targets_vol_only, finalist_metrics, posthoc_extremes
    posthoc_extremes()
    alt_targets_vol_only()
    finalist_metrics()


def stage_figures():
    from src.research.r6_figures import all_figures
    all_figures()


def stage_tracker():
    from src.research.r6_common import export_tracker
    from src.research.r6_log import log_lines
    n = log_lines()
    df = export_tracker()
    log.info("Tracker: %d experimentos (%d de las líneas 2, 3, 5 y 6)", len(df), n)


STAGES = {"audit": stage_audit, "pit": stage_pit, "calib_tune": stage_calib_tune, "calib_eval": stage_calib_eval,
          "tune": stage_tune, "lines_tune": stage_lines_tune, "decide": stage_decide, "lines_eval": stage_lines_eval,
          "posthoc": stage_posthoc, "figures": stage_figures, "tracker": stage_tracker}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", required=True, choices=sorted(STAGES))
    a = ap.parse_args()
    t0 = time.time()
    STAGES[a.stage]()
    log.info("Fase %s completada en %.1f min", a.stage, (time.time() - t0) / 60)


if __name__ == "__main__":
    main()
