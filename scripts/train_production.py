"""CLI: entrena y versiona los modelos de producción seleccionados en validación.

Uso:
    python -m scripts.train_production
"""
from __future__ import annotations

import sys

from src.models.production import train_production


def main() -> int:
    meta = train_production()
    print(f"Modelo de producción {meta['version']} (datos hasta {meta['last_data_date']})")
    for h, m in meta["horizons"].items():
        print(f"  h={h}: clf={m['clf']['model']} ({m['calibration']}), reg={m['reg']['model']}, "
              f"confianza={(m.get('confidence') or {}).get('level')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
