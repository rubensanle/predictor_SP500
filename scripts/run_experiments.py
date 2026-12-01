"""CLI: experimentos de modelado reproducibles.

Etapas (en orden):
    tune      ajuste de hiperparámetros en la ventana 2000-2009
    ablation  selección de familias de variables/fuentes en la ventana 2010-2020
    final     backtest walk-forward de todos los candidatos 2000-hoy + calibración
    report    métricas, contrastes, regímenes, selección e informes Markdown
    all       todas las anteriores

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
    ap.add_argument("--stage", choices=["tune", "ablation", "final", "report", "all"], default="all")
    args = ap.parse_args()
    from src.models import experiments as ex

    stages = ["tune", "ablation", "final", "report"] if args.stage == "all" else [args.stage]
    data = ex.load_dataset() if any(s != "report" for s in stages) else None
    for st in stages:
        t0 = time.time()
        log.info("=== Etapa %s ===", st)
        if st == "tune":
            ex.stage_tune(data)
        elif st == "ablation":
            ex.stage_ablation(data)
        elif st == "final":
            ex.stage_final(data)
        elif st == "report":
            from src.evaluation.reports import build_all_reports
            build_all_reports()
        log.info("Etapa %s terminada en %.1f s", st, time.time() - t0)
    return 0


if __name__ == "__main__":
    sys.exit(main())
