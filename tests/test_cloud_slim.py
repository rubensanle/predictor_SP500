"""La app publicada solo instala app/requirements.txt: el asistente debe funcionar sin las librerías pesadas.

Se ejecuta en un proceso aparte que bloquea scikit-learn, SciPy, arch, statsmodels y los modelos de árboles, y recorre
lo que usa la app desplegada: base de datos y biblioteca base, duplicados y búsqueda, simulación, estrés, renta fija
y las herramientas de solo lectura del asistente.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

SCRIPT = r'''
import importlib.abc, json, os, sys, tempfile

BLOCKED = ("sklearn", "scipy", "arch", "statsmodels", "xgboost", "lightgbm", "catboost", "torch", "shap", "optuna",
           "yfinance")

class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in BLOCKED:
            raise ModuleNotFoundError(f"No module named '{name}' (bloqueado: no está en app/requirements.txt)")
        return None

sys.meta_path.insert(0, Block())
os.environ["ASSISTANT_DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "slim.db").replace(os.sep, "/")

from src.assistant import accounts, db, tools
from src.knowledge import library
from src.knowledge.base_library import ensure_base_library
from src.simulation.engine import SimulationSpec, StrategySpec, simulate, stress_test
from src.simulation.fixed_income import FixedIncomeSpec, evaluate

eng = db.get_engine()
ensure_base_library(eng)
acc = accounts.register("nube_slim", "clave-segura-123", engine=eng)
text = "La Reserva Federal mantuvo los tipos sin cambios y la inflación subyacente se moderó en noviembre."
assert library.add_document(acc.id, "Nota", text, doc_type="nota_usuario", category="tipos", engine=eng)["created"]
near = library.add_document(acc.id, "Nota 2", text + " Fin.", doc_type="nota_usuario", category="tipos", engine=eng)
assert near.get("near_duplicate_of"), near
assert library.search(acc.id, "Reserva Federal tipos", engine=eng)
res = simulate(SimulationSpec(amount=10000, years=2, n_sims=1000, currency="EUR",
                              strategies=[StrategySpec("lump_sum"), StrategySpec("dca", tranches=6)]))
assert res["strategies"][0]["final_net"]["p50"] > 0
assert stress_test(SimulationSpec(amount=10000, years=3))["scenarios"]
assert evaluate(FixedIncomeSpec(amount=1000, rate=0.03, basis="tae", months=12))["result"]["final_net"] > 1000
ctx = tools.ToolContext(account_id=acc.id, username=acc.username, engine=eng)
for name, args in (("get_current_predictions", {"horizon": 5}), ("get_model_info", {}), ("get_market_context", {}),
                   ("search_library", {"query": "Bogle costes"}), ("list_lab_items", {}), ("list_decisions", {}),
                   ("evaluate_fixed_income", {"amount": 1000, "rate": 0.03, "basis": "desconocida", "months": 12})):
    out, err = tools.run_tool(name, args, ctx)
    assert not err, (name, out[:300])

# La app completa (barra lateral, registro, pestañas del asistente) con las mismas dependencias.
from streamlit.testing.v1 import AppTest
at = AppTest.from_file("app/streamlit_app.py", default_timeout=180)
at.run()
assert not at.exception, at.exception
assert not [e.value for e in at.error], [e.value for e in at.error]
at.text_input(key="reg_user").input("nube_ui")
at.text_input(key="reg_pw").input("clave-segura-123")
at.text_input(key="reg_pw2").input("clave-segura-123")
at.checkbox(key="reg_ok").check()
at.button(key="reg_submit").click().run()
assert not at.exception, at.exception
assert at.session_state["account"].username == "nube_ui"
assert not [e.value for e in at.error], [e.value for e in at.error]
print("OK")
'''


@pytest.mark.skipif(not (ROOT / "reports" / "assistant" / "market_model.json").exists(),
                    reason="Falta reports/assistant/market_model.json")
def test_assistant_runs_with_cloud_dependencies_only():
    r = subprocess.run([sys.executable, "-c", SCRIPT], cwd=ROOT, capture_output=True, text=True, timeout=300,
                       encoding="utf-8", env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0 and r.stdout.strip().endswith("OK"), r.stderr[-3000:]
