"""CLI: experimentos de modelado reproducibles.

Etapas (en orden):
    tune      ajuste de hiperparámetros en la ventana 2000-2009
    tune_b    ajuste de los modelos del bloque B (parsimonioso, historia larga, panel) en 2000-2009
    tune_c    ajuste de los modelos de la ronda 3 (solo sesión asiática) en 2000-2009
    round4    candidatos de la ronda 4 (nowcast propagado, opinión) añadidos al backtest existente
    round7    candidato de la ronda 7 (asia_shift: sesión asiática como desplazamiento de la frecuencia base,
              dirección a 5 sesiones) añadido al backtest existente
    risk      bloque A: volatilidad futura, rango probable y caídas fuertes (ajuste, backtest e informe)
    ablation  selección de familias de variables/fuentes en la ventana 2010-2020
    final     backtest walk-forward de todos los candidatos 2000-hoy + calibración
    report    métricas, contrastes, regímenes, selección e informes Markdown
    all       todas las anteriores

Ronda 5 (5, 20 y 60 sesiones; docs/ROUND5_PREREGISTRATION.md), en orden:
    r5_tune      Optuna/rejilla en las ventanas de ajuste (S: 2000-2009, L: 1975-1989)
    r5_oos       predicciones walk-forward de finalistas, batería y baselines de cada protocolo
    r5_calmix    batería promediada, mezcla online y calibración elegida en el ajuste
    r5_evaluate  regla de decisión preregistrada, diagnósticos de fiabilidad e informe JSON
    round5       las cuatro anteriores

Uso:
    python -m scripts.run_experiments --stage all
"""
from __future__ import annotations

import argparse
import sys
import time

from src.utils.logging_setup import get_logger

log = get_logger("run_experiments")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stage", choices=["tune", "tune_b", "tune_c", "ablation", "final", "round4", "round7", "round8", "risk",
                                        "report", "all",
                                        "r5_tune", "r5_oos", "r5_calmix", "r5_evaluate", "round5"],
                    default="all")
    ap.add_argument("--only", nargs="*", default=None, help="ronda 5: limitar a candidatos cuyo nombre contenga...")
    args = ap.parse_args()
    from src.models import experiments as ex

    stages = (["tune", "tune_b", "tune_c", "ablation", "risk", "final", "round4", "round7", "report"]
              if args.stage == "all"
              else ["r5_tune", "r5_oos", "r5_calmix", "r5_evaluate"] if args.stage == "round5" else [args.stage])
    data = ex.load_dataset() if any(s not in ("report", "r5_calmix", "r5_evaluate") for s in stages) else None
    if data is not None and any(s.startswith("r5_") for s in stages):
        from src.models import blocke
        data = blocke.add_round5_columns(data)
    for st in stages:
        t0 = time.time()
        log.info("=== Etapa %s ===", st)
        if st == "tune":
            ex.stage_tune(data)
        elif st == "tune_b":
            from src.models import blockb
            blockb.stage_tune_b(data)
        elif st == "tune_c":
            from src.models import blockc
            blockc.stage_tune_c(data)
        elif st == "risk":
            from src.models import risk
            risk.stage_risk(data)
        elif st == "ablation":
            ex.stage_ablation(data)
        elif st == "final":
            ex.stage_final(data)
        elif st == "round4":
            from src.models import blockd
            blockd.stage_round4(data)
        elif st == "round7":
            from src.models import asia_shift
            asia_shift.stage_round7(data)
        elif st == "round8":
            from src.models import risk
            risk.stage_round8(data)
        elif st == "r5_tune":
            from src.models import blocke
            blocke.stage_tune(data, args.only)
        elif st == "r5_oos":
            from src.models import blocke
            blocke.stage_oos(data, args.only)
        elif st == "r5_calmix":
            from src.models import blocke
            blocke.stage_calibrate_and_mix(data)
        elif st == "r5_evaluate":
            from src.models import blocke
            blocke.stage_evaluate()
        elif st == "report":
            from src.evaluation.reports import build_all_reports
            build_all_reports()
        log.info("Etapa %s terminada en %.1f s", st, time.time() - t0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
