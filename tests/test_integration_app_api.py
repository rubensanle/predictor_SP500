"""Tests de integración de la aplicación web y de la API.

Usan los artefactos reales del repositorio (registro, métricas, modelo). Si no existen (repositorio
recién clonado sin ejecutar el pipeline) se omiten con un mensaje explícito.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _has_artifacts() -> bool:
    """Requiere métricas, un modelo de producción con sus ficheros y el dataset (no versionados en Git)."""
    import json

    prod = ROOT / "models" / "production.json"
    if not (ROOT / "reports" / "metrics_summary.json").exists() or not prod.exists():
        return False
    version = json.loads(prod.read_text(encoding="utf-8")).get("version", "")
    return ((ROOT / "models" / version / "metadata.json").exists()
            and (ROOT / "data" / "processed" / "dataset.parquet").exists())


HAS_ARTIFACTS = _has_artifacts()
pytestmark = pytest.mark.skipif(not HAS_ARTIFACTS, reason="Ejecute el pipeline completo para generar artefactos")


def test_api_endpoints():
    from fastapi.testclient import TestClient

    from src.api.main import app

    client = TestClient(app)
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] in ("ok", "warning", "critical")
    r = client.get("/metrics")
    assert r.status_code == 200 and set(r.json()["selection"]) == {"1", "5", "20", "60"}
    r = client.get("/model")
    assert r.status_code == 200 and r.json()["version"].startswith("v")
    r = client.get("/predictions/history", params={"horizon": 7})
    assert r.status_code == 400
    r = client.get("/predictions/latest")
    if r.status_code == 200:
        preds = r.json()["predictions"]
        for v in preds.values():
            p = v["latest_valid"]
            if p:
                assert abs(p["prob_up"] + p["prob_down"] - 1) < 1e-9  # suman 100 %


@pytest.fixture
def isolated_src_modules():
    """La app descarga los módulos de src/ al arrancar (`_drop_stale_src_modules`), pensado para el proceso
    persistente de Streamlit Cloud. AppTest la ejecuta en el proceso de pytest: sin restaurar sys.modules, los tests
    posteriores verían dos copias de cada módulo (clases distintas, catálogo de variables vacío)."""
    import sys

    before = {n: m for n, m in sys.modules.items() if n == "src" or n.startswith("src.")}
    had_mtimes = hasattr(sys, "_sp500_src_mtimes")
    try:
        yield
    finally:
        for n in [n for n in sys.modules if n == "src" or n.startswith("src.")]:
            if n not in before:
                sys.modules.pop(n, None)
        sys.modules.update(before)
        if not had_mtimes and hasattr(sys, "_sp500_src_mtimes"):
            del sys._sp500_src_mtimes


PAGES = ("inicio", "predicciones", "simulador", "historico", "rendimiento")


def test_streamlit_app_renders_without_errors(isolated_src_modules):
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=180)
    at.run()
    assert not at.exception, at.exception
    texts = " ".join(m.value for m in at.markdown)
    assert "informativa y experimental" in texts
    assert at.radio(key="nav").options == [
        ":material/space_dashboard: Inicio", ":material/insights: Predicciones",
        ":material/casino: Simulador Monte Carlo", ":material/history: Histórico",
        ":material/query_stats: Rendimiento del modelo"]
    # Inicio muestra el acierto direccional del test 2021-hoy y el régimen de mercado publicado.
    assert "Acierto direccional" in texts and "Régimen de mercado" in texts
    m = json.loads((ROOT / "reports" / "metrics_summary.json").read_text(encoding="utf-8"))
    acc = m["horizons"]["5"]["test"]["clf"][m["selection"]["5"]["clf_candidate"]]["accuracy"]
    assert f"{100 * acc:.1f} %".replace(".", ",") in texts
    reg = json.loads((ROOT / "reports" / "current_regime.json").read_text(encoding="utf-8"))
    assert ("Alcista" if reg["trend_up"] else "Bajista") + " · volatilidad" in texts
    # El asistente, la metodología y las etiquetas de fiabilidad ya no forman parte de la app.
    assert "Asistente" not in texts and "Metodología" not in texts and "Fiabilidad" not in texts
    # Cambiar de horizonte no debe romper la app
    for h in (1, 20, 60):
        at.segmented_control(key="h_sel").set_value(h).run()
        assert not at.exception
    for page in PAGES:
        at.radio(key="nav").set_value(page).run()
        assert not at.exception, (page, at.exception)
        assert not [e.value for e in at.error], (page, [e.value for e in at.error])


def test_simulator_page_runs_and_reruns(isolated_src_modules):
    """El simulador Monte Carlo se calcula al entrar y al pulsar «Lanzar simulación» con otros parámetros."""
    from streamlit.testing.v1 import AppTest

    at = AppTest.from_file(str(ROOT / "app" / "streamlit_app.py"), default_timeout=180)
    at.query_params["p"] = "simulador"
    at.run()
    assert not at.exception, at.exception
    first = at.session_state["mc_res"]
    assert first["paths"] and first["final_samples"]
    at.slider[0].set_value(3)
    at.button[0].click().run()
    assert not at.exception, at.exception
    assert at.session_state["mc_res"]["inputs"]["years"] == 3


def test_prediction_contract():
    from src.inference.service import latest_valid_by_horizon

    data = latest_valid_by_horizon()
    for h, item in data.items():
        p = item["latest_valid"]
        if p is None:
            continue
        assert 0 < p["prob_up"] < 1
        assert p["reference_price"] > 0 and p["model_version"] and p["as_of_date"] < p["target_date"]


def test_live_charts_build_from_registry():
    """Los gráficos de predicho vs. real se construyen con las predicciones oficiales registradas."""
    import sys

    import pandas as pd
    sys.path.insert(0, str(ROOT))
    from app import components as ui
    from src.inference import service

    df = service.predictions_frame()
    p = df[(df["horizon"] == 1) & df["official"] & (df["status"] != "invalid")]
    if p.empty:
        pytest.skip("Registro sin predicciones")
    fig = ui.live_price_chart(df, 1)
    names = {t.name for t in fig.data} | {t.name for t in ui.live_prob_chart(p).data}
    assert "Valor real (cierre)" in names and "Valor predicho" in names and "P(subida) emitida" in names
    # El valor predicho es precio de referencia × (1 + retorno esperado), situado en la fecha de vencimiento.
    pred = next(t for t in fig.data if t.name == "Valor predicho")
    first = p.sort_values("target_date").iloc[0]
    assert abs(pred.y[0] - first["reference_price"] * (1 + first["expected_return"])) < 1e-6
    # Los cierres reales salen del propio registro: referencia de cada día y precio realizado de las evaluadas.
    real = ui.real_closes(df)
    ev = df[df["status"] == "evaluated"]
    for r in ev.itertuples():
        assert abs(real[pd.Timestamp(r.realized_date)] - r.realized_price) / r.realized_price < 0.01
