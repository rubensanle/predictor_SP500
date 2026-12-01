"""CLI: descarga de datos de todas las fuentes.

Uso:
    python -m scripts.run_ingestion              # incremental
    python -m scripts.run_ingestion --mode full  # histórico completo
    python -m scripts.run_ingestion --providers yahoo cboe
"""
from __future__ import annotations

import argparse
import sys

from src.ingestion.pipeline import PROVIDERS, run_ingestion


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--mode", choices=["incremental", "full"], default="incremental")
    ap.add_argument("--providers", nargs="*", default=list(PROVIDERS), choices=list(PROVIDERS))
    args = ap.parse_args()
    summary = run_ingestion(args.mode, tuple(args.providers))
    for r in summary["results"]:
        print(f"{r['provider']:6s} {r['series_id']:10s} {r['status']:8s} rows={r['rows']:>6} "
              f"last={r['last_date']} {r['error'] or ''}")
    # Código de salida != 0 solo si falla la serie objetivo (sin ella no hay predicción posible).
    target_failed = any(r["series_id"] == "GSPC" and r["status"] != "ok" for r in summary["results"])
    return 1 if target_failed else 0


if __name__ == "__main__":
    sys.exit(main())
