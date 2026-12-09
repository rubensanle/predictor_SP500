"""Laboratorio: regla LAB-1 sin mirar al futuro, especificación congelada, aprobación explícita y reversión.

Usa datos sintéticos y rutas temporales: nunca toca models/ ni los datos reales.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from src.assistant import accounts, db
from src.lab import apply as lab_apply
from src.lab import experiment, registry
from src.lab.registry import LabError

PW = "clave-segura-123"


def _synthetic(signal: float, seed: int = 0):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2000-01-03", "2024-12-31")
    x = pd.Series(rng.standard_normal(len(dates)), index=dates, name="var_test")
    p_true = 1 / (1 + np.exp(-(0.12 + signal * x.to_numpy())))
    y = (rng.random(len(dates)) < p_true).astype(float)
    ret = 0.0003 + signal * 0.004 * x.to_numpy() + 0.01 * rng.standard_normal(len(dates))
    base = dict(date=dates, end_date=dates + pd.Timedelta(days=1), horizon=1, fold=0)
    clf = pd.DataFrame({**base, "task": "clf", "model": "m", "pred": 0.53, "pred_none": 0.53,
                        "pred_sigmoid": np.nan, "pred_isotonic": np.nan, "y": y})
    reg = pd.DataFrame({**base, "task": "reg", "model": "r", "pred": 0.0003, "pred_none": np.nan,
                        "pred_sigmoid": np.nan, "pred_isotonic": np.nan, "y": ret})
    return pd.concat([clf, reg], ignore_index=True), x


@pytest.fixture(autouse=True)
def fake_selection(monkeypatch):
    sel = {"selection": {"1": {"clf_candidate": "m", "reg_model": "r"}}}
    monkeypatch.setattr(experiment, "read_json", lambda *a, **k: sel)


@pytest.fixture()
def tmp_models(tmp_path, monkeypatch):
    adopted = tmp_path / "models" / "adopted.json"
    adopted.parent.mkdir()
    monkeypatch.setattr(lab_apply, "adopted_path", lambda: adopted)
    vdir = tmp_path / "models" / "adopted_versions"

    def _vd():
        vdir.mkdir(exist_ok=True)
        return vdir
    monkeypatch.setattr(registry, "versions_dir", _vd)
    return adopted


@pytest.fixture()
def eng(tmp_path):
    e = db.get_engine(f"sqlite:///{(tmp_path / 'lab.db').as_posix()}")
    yield e
    e.dispose()


def test_informative_variable_passes_and_noise_fails():
    oos, x = _synthetic(0.5)
    good = experiment.run_lab1({"variable": {"name": "x"}, "horizons": [1]}, oos=oos, feature=x)
    assert good["summary"] == {"h1_clf": True, "h1_reg": True}
    v = good["results"]["h1_clf"]["validation"]
    assert v["loss_aug"] < v["loss_prod"] and v["share_years_improved"] >= 0.6
    assert "test" in good["results"]["h1_clf"]
    oos_n, _ = _synthetic(0.5, seed=1)
    noise = pd.Series(np.random.default_rng(9).standard_normal(len(x)), index=x.index)
    bad = experiment.run_lab1({"variable": {"name": "ruido"}, "horizons": [1]}, oos=oos_n, feature=noise)
    assert bad["summary"] == {"h1_clf": False, "h1_reg": False}


def test_walk_forward_never_uses_future():
    oos, x = _synthetic(0.5)
    clf, _, _ = experiment.production_oos(1, oos)
    wf1 = experiment.walk_forward(clf, x, "clf", 1, experiment.rule())
    x2 = x.copy()
    x2[x2.index >= "2016-01-01"] = 999.0   # alterar el futuro no puede cambiar predicciones de años anteriores
    wf2 = experiment.walk_forward(clf, x2, "clf", 1, experiment.rule())
    past = wf1["date"] < "2016-01-01"
    np.testing.assert_allclose(wf1.loc[past, "aug"].to_numpy(dtype=float), wf2.loc[past, "aug"].to_numpy(dtype=float))
    assert wf1.loc[wf1["date"] < "2010-01-01", "aug"].isna().all()   # sin predicciones fuera de validación/test


def test_missing_feature_falls_back_to_production():
    oos, x = _synthetic(0.5)
    x[(x.index >= "2012-01-01") & (x.index < "2013-01-01")] = np.nan
    clf, _, _ = experiment.production_oos(1, oos)
    wf = experiment.walk_forward(clf, x, "clf", 1, experiment.rule())
    gap = (wf["date"] >= "2012-01-01") & (wf["date"] < "2013-01-01")
    assert np.allclose(wf.loc[gap, "aug"].astype(float), 0.53)


def _hyp_ready(eng, acc, monkeypatch):
    hid = registry.create_hypothesis(acc.id, "variable", "Variable de prueba", "Motivo documentado",
                                     variable_spec={"source": "panel", "column": "var_test"}, engine=eng)
    monkeypatch.setattr("src.lab.variables.data_check", lambda spec: {"passes_data_check": True})
    assert registry.check_data(acc.id, hid, engine=eng)["passes_data_check"]
    return hid


def test_full_flow_requires_admin_approval_and_is_reversible(eng, tmp_models, monkeypatch):
    acc = accounts.register("investigador", PW, engine=eng)
    hid = _hyp_ready(eng, acc, monkeypatch)
    oos, x = _synthetic(0.5)
    exp = registry.create_experiment(acc.id, hid, horizons=[1], engine=eng)
    res = registry.run_experiment(acc.id, exp["id"], engine=eng, oos=oos, feature=x)
    assert res["status"] == "terminado" and res["result"]["summary"]["h1_clf"]
    assert registry.get_hypothesis(acc.id, hid, engine=eng)["status"] == "supera_regla"
    assert not tmp_models.exists()  # ejecutar un experimento no cambia la producción

    with pytest.raises(LabError, match="administrador"):
        registry.adopt(exp["id"], 1, "clf", "investigador", is_admin=False, confirm_text="APROBAR", engine=eng,
                       oos=oos, feature=x)
    with pytest.raises(LabError, match="APROBAR"):
        registry.adopt(exp["id"], 1, "clf", "admin", is_admin=True, confirm_text="sí", engine=eng, oos=oos, feature=x)
    out = registry.adopt(exp["id"], 1, "clf", "admin", is_admin=True, confirm_text="aprobar", engine=eng,
                         oos=oos, feature=x)
    data = json.loads(tmp_models.read_text(encoding="utf-8"))
    entry = data["entries"][0]
    assert entry["active"] and entry["column"] == "var_test" and entry["coef"]["b_feat"] > 0
    assert data["history"][-1]["action"] == "adopt"

    panel = pd.DataFrame({"var_test": [0.0, 2.0]}, index=pd.to_datetime(["2025-01-02", "2025-01-03"]))
    p2, r2, info = lab_apply.apply_adopted(1, 0.53, 0.0003, panel)
    assert info["applied"] == [entry["id"]] and p2 > 0.53 and r2 == 0.0003
    p_other, _, info_other = lab_apply.apply_adopted(5, 0.53, 0.0003, panel)
    assert p_other == 0.53 and not info_other["applied"]

    registry.revert(entry["id"], "admin", is_admin=True, engine=eng)
    assert lab_apply.apply_adopted(1, 0.53, 0.0003, panel)[0] == 0.53
    versions = registry.list_versions()
    assert versions
    registry.rollback(versions[-1], "admin", is_admin=True)   # vuelve a la versión con el aumento activo
    data = json.loads(tmp_models.read_text(encoding="utf-8"))
    assert data["entries"][0]["active"] and [h["action"] for h in data["history"]][-3:] == ["adopt", "revert",
                                                                                            "rollback"]
    with pytest.raises(LabError):
        registry.rollback("../../etc/passwd", "admin", is_admin=True)


def test_failed_rule_cannot_be_adopted(eng, tmp_models, monkeypatch):
    acc = accounts.register("investigadora", PW, engine=eng)
    hid = _hyp_ready(eng, acc, monkeypatch)
    oos, x = _synthetic(0.0, seed=3)
    exp = registry.create_experiment(acc.id, hid, horizons=[1], engine=eng)
    registry.run_experiment(acc.id, exp["id"], engine=eng, oos=oos, feature=x)
    with pytest.raises(LabError, match="no supera"):
        registry.adopt(exp["id"], 1, "clf", "admin", is_admin=True, confirm_text="APROBAR", engine=eng,
                       oos=oos, feature=x)
    assert not tmp_models.exists()


def test_tampered_spec_is_rejected(eng, monkeypatch):
    acc = accounts.register("tramposo", PW, engine=eng)
    hid = _hyp_ready(eng, acc, monkeypatch)
    exp = registry.create_experiment(acc.id, hid, horizons=[1], engine=eng)
    with eng.begin() as c:
        row = c.execute(db.experiments.select().where(db.experiments.c.id == exp["id"])).first()
        spec = json.loads(row.spec_json)
        spec["rule"]["max_holm_p"] = 0.9   # relajar la regla después de congelarla
        c.execute(db.experiments.update().where(db.experiments.c.id == exp["id"]).values(spec_json=json.dumps(spec)))
    with pytest.raises(LabError, match="cambiaron"):
        registry.run_experiment(acc.id, exp["id"], engine=eng)


def test_external_series_cannot_be_adopted_directly(eng, tmp_models, monkeypatch):
    acc = accounts.register("macro_fan", PW, engine=eng)
    hid = registry.create_hypothesis(acc.id, "variable", "Serie FRED", "Motivo",
                                     variable_spec={"source": "fred", "series_id": "DGS10", "frequency": "daily"},
                                     engine=eng)
    monkeypatch.setattr("src.lab.variables.data_check", lambda spec: {"passes_data_check": True})
    registry.check_data(acc.id, hid, engine=eng)
    oos, x = _synthetic(0.5)
    exp = registry.create_experiment(acc.id, hid, horizons=[1], engine=eng)
    registry.run_experiment(acc.id, exp["id"], engine=eng, oos=oos, feature=x)
    with pytest.raises(LabError, match="ingesta"):
        registry.adopt(exp["id"], 1, "clf", "admin", is_admin=True, confirm_text="APROBAR", engine=eng,
                       oos=oos, feature=x)
