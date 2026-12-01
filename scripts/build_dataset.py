"""CLI: limpieza/validación + construcción del dataset de features y targets.

Uso:
    python -m scripts.build_dataset
"""
from __future__ import annotations

import sys

from src.features.build import build_dataset
from src.preprocessing.clean import build_processed
from src.preprocessing.report import write_quality_report


def main() -> int:
    quality = build_processed()
    catalog = build_dataset()
    write_quality_report(quality, catalog)
    print(f"Panel {quality['panel']} | data_version={quality['data_version']} | "
          f"dataset_version={catalog['dataset_version']} | features={len(catalog['features'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
