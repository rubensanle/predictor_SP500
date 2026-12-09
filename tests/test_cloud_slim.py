"""La app publicada solo instala app/requirements.txt: debe funcionar sin las librerías pesadas.

Se ejecuta en un proceso aparte que bloquea scikit-learn, SciPy, arch, statsmodels, los modelos de árboles y las
dependencias del asistente (que ya no forma parte de la app), y recorre lo que usa la app desplegada: el simulador
Monte Carlo, el estrés, la renta fija y todas las páginas de la interfaz.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r'''
import importlib.abc, sys

BLOCKED = ("sklearn", "scipy", "arch", "statsmodels", "xgboost", "lightgbm", "catboost", "torch", "shap", "optuna",
           "yfinance", "anthropic", "sqlalchemy", "psycopg2", "jsonschema", "pypdf", "bs4", "requests")

class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in BLOCKED:
            raise ModuleNotFoundError(f"No module named '{name}' (bloqueado: no está en app/requirements.txt)")
        return None

sys.meta_path.insert(0, Block())

from src.simulation.engine import SimulationSpec, StrategySpec, simulate, stress_test
from src.simulation.fixed_income import FixedIncomeSpec, evaluate

res = simulate(SimulationSpec(amount=10000, years=2, n_sims=1000, currency="EUR",
                              strategies=[StrategySpec("lump_sum"), StrategySpec("dca", tranches=6)]), n_paths=40)
assert res["strategies"][0]["final_net"]["p50"] > 0
assert len(res["paths"][0]["values"]) == 40 and len(res["final_samples"][1]["values"]) == 1000
assert stress_test(SimulationSpec(amount=10000, years=3))["scenarios"]
assert evaluate(FixedIncomeSpec(amount=1000, rate=0.03, basis="tae", months=12))["result"]["final_net"] > 1000

from streamlit.testing.v1 import AppTest
at = AppTest.from_file("app/streamlit_app.py", default_timeout=240)
at.run()
assert not at.exception, at.exception
for page in ("predicciones", "simulador", "historico", "rendimiento", "inicio"):
    at.radio(key="nav").set_value(page).run()
    assert not at.exception, (page, at.exception)
    assert not [e.value for e in at.error], (page, [e.value for e in at.error])
print("OK")
'''


@pytest.mark.skipif(not (ROOT / "reports" / "assistant" / "market_model.json").exists(),
                    reason="Falta reports/assistant/market_model.json")
def test_app_runs_with_cloud_dependencies_only():
    r = subprocess.run([sys.executable, "-c", SCRIPT], cwd=ROOT, capture_output=True, text=True, timeout=400,
                       encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, check=False)
    assert r.returncode == 0 and r.stdout.strip().endswith("OK"), r.stderr[-3000:]
