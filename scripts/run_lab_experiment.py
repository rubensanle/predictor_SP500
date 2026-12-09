"""Ejecuta experimentos del laboratorio en cola (local; necesita el dataset y la tabla OOS).

    python -m scripts.run_lab_experiment --list
    python -m scripts.run_lab_experiment --id 3

Nunca modifica la producción: la adopción de un resultado solo se hace desde la interfaz local, por un
administrador y con confirmación explícita.
"""
from __future__ import annotations

import argparse
import json

from src.lab import registry


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--id", type=int, help="experimento a ejecutar")
    ap.add_argument("--list", action="store_true", help="lista los experimentos")
    a = ap.parse_args()
    if a.list or not a.id:
        for e in registry.list_experiments():
            print(e["id"], e["status"], e["spec"].get("variable", {}).get("name"), e["spec_sha256"][:12],
                  json.dumps((e.get("result") or {}).get("summary", {}), ensure_ascii=False))
        return 0
    exp = registry.run_experiment(None, a.id)
    print(json.dumps({"status": exp["status"], "error": exp.get("error"),
                      "summary": (exp.get("result") or {}).get("summary")}, ensure_ascii=False, indent=2))
    return 0 if exp["status"] == "terminado" else 1


if __name__ == "__main__":
    raise SystemExit(main())
