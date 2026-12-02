"""Tests de las ampliaciones: nuevas fuentes (CFTC, FINRA), point-in-time, bloque A (riesgo) y bloque B."""
from __future__ import annotations

import io
import sqlite3
import zipfile

import numpy as np
import pandas as pd
import pytest

from src.ingestion import cftc, finra
from src.models import blockb, risk
from src.preprocessing.clean import pit_align
from src.utils.market_calendar import sessions


def _cot_zip() -> bytes:
    rows = ["\"Market and Exchange Names\",\"As of Date in Form YYYY-MM-DD\",\"CFTC Contract Market Code\","
            "\"Open Interest (All)\",\"Noncommercial Positions-Long (All)\",\"Noncommercial Positions-Short (All)\","
            "\"Commercial Positions-Long (All)\",\"Commercial Positions-Short (All)\"",
            "\"S&P 500 STOCK INDEX\",2024-01-02,138741,1000,300,100,500,700",
            "\"E-MINI S&P 500\",2024-01-02,13874A,5000,1000,500,2500,3000",
            "\"OTHER\",2024-01-02,999999,1,1,1,1,1"]
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("annual.txt", "\n".join(rows))
    return buf.getvalue()


def test_parse_cot_combines_contracts_in_big_equivalents():
    df = cftc.parse_cot_zip(_cot_zip(), {"138741": 1.0, "13874A": 0.2})
    r = df.loc["2024-01-02"]
    assert r["open_interest"] == pytest.approx(1000 + 5000 * 0.2)
    assert r["noncomm_long"] - r["noncomm_short"] == pytest.approx((300 - 100) + (1000 - 500) * 0.2)
    assert r["n_contracts"] == 2


def test_parse_finra_month_end():
    x = pd.DataFrame({"Year-Month": ["2024-02", "2024-01"],
                      "Debit Balances in Customers' Securities Margin Accounts": [800, 750]})
    buf = io.BytesIO()
    x.to_excel(buf, index=False)
    df = finra.parse_margin_xlsx(buf.getvalue())
    assert list(df.index) == [pd.Timestamp("2024-01-31"), pd.Timestamp("2024-02-29")]
    html = '<a href="/sites/default/files/2021-03/margin-statistics.xlsx">x</a>'
    assert finra.find_xlsx_url(html).startswith("https://www.finra.org/")


def test_pit_align_uses_next_session_after_release():
    idx = sessions("2024-01-02", "2024-01-31")
    vals = pd.DataFrame({"v": [1.0, 2.0]}, index=pd.to_datetime(["2024-01-02", "2024-01-09"]))
    rel = pd.Series(pd.to_datetime(["2024-01-05", "2024-01-12"]))
    al = pit_align(vals, rel, idx)
    assert np.isnan(al.loc["2024-01-05", "v"]) and al.loc["2024-01-08", "v"] == 1.0
    assert al.loc["2024-01-12", "v"] == 1.0 and al.loc["2024-01-16", "v"] == 2.0  # 15-ene festivo (MLK)


def test_risk_targets_future_and_predictors_past(synthetic_dataset):
    d = risk.add_risk_columns(synthetic_dataset)
    r = np.log(synthetic_dataset["close"]).diff()
    t = d.index[500]
    pos = d.index.get_loc(t)
    expected = np.sqrt((r.iloc[pos + 1:pos + 21] ** 2).mean() * 252)
    assert d.loc[t, "vol_fut_20"] == pytest.approx(expected)
    assert d["crash_5"].dropna().isin([0, 1]).all()
    assert d[["vol_fut_60", "logvol_60", "crash_60"]].iloc[-60:].isna().all().all()  # futuro desconocido
    # Los predictores no cambian si se altera el futuro
    alt = synthetic_dataset.copy()
    alt.loc[alt.index > t, "close"] *= 1.3
    d2 = risk.add_risk_columns(alt)
    assert d.loc[t, "log_rv_20"] == d2.loc[t, "log_rv_20"]


def test_pinball_loss():
    y = np.array([0.0, 1.0])
    assert risk.pinball(y, np.array([0.5, 0.5]), 0.9).tolist() == pytest.approx([0.05, 0.45])


def test_shrink_equals_baseline_when_signal_is_useless(monkeypatch, tmp_path):
    """Si la señal no ayuda en el pasado, la contracción elige w = 0 y reproduce el baseline."""
    monkeypatch.setattr(blockb, "path", lambda key: tmp_path)
    monkeypatch.setattr(blockb, "horizons", lambda: [5])
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2000-01-03", periods=2600)
    y = (rng.uniform(size=len(idx)) < 0.55).astype(float)
    rows = []
    for model, pred in (("hist_mean", np.full(len(idx), 0.55)), ("logistic", np.full(len(idx), 0.55)),
                        ("xgboost", rng.uniform(0.2, 0.8, len(idx))), ("lightgbm", rng.uniform(0.2, 0.8, len(idx)))):
        rows.append(pd.DataFrame({"date": idx, "pred": pred, "y": y, "end_date": idx + pd.Timedelta(days=7),
                                  "fold": idx.year.astype(str), "horizon": 5, "task": "clf", "model": model}))
    long = pd.concat(rows, ignore_index=True)
    out = blockb.combination_candidates(long)
    shrink = [o for o in out if o["model"].iloc[0] == "shrink" and o["task"].iloc[0] == "clf"][0]
    late = shrink[shrink["date"] >= "2005-01-01"]
    np.testing.assert_allclose(late["pred"].values, 0.55, atol=1e-9)


def test_registry_migration_adds_columns(tmp_path):
    from src.inference.registry import MIGRATIONS, PredictionRegistry
    db = tmp_path / "old.db"
    with sqlite3.connect(db) as c:  # esquema antiguo, sin columnas de riesgo
        c.execute("CREATE TABLE predictions (id INTEGER PRIMARY KEY, as_of_date TEXT, horizon INTEGER, "
                  "model_version TEXT, status TEXT)")
        c.execute("INSERT INTO predictions (as_of_date, horizon, model_version, status) VALUES "
                  "('2024-01-02', 1, 'v0', 'pending')")
    PredictionRegistry(db)
    with sqlite3.connect(db) as c:
        cols = {r[1] for r in c.execute("PRAGMA table_info(predictions)")}
        n = c.execute("SELECT COUNT(*) FROM predictions").fetchone()[0]
    assert set(MIGRATIONS) <= cols and n == 1  # se conserva la fila existente


def test_asia_overnight_uses_next_session_only_if_closed_before_run(tmp_path, monkeypatch):
    """Para el cierre de EE. UU. en t se usa la primera sesión asiática POSTERIOR a t, solo si cerró antes de la
    ejecución del flujo (siguiente día laborable a las 09:00 de Madrid)."""
    from src.preprocessing import clean
    monkeypatch.setattr(clean, "get_sources", lambda: {"asia_overnight": {"markets": {"N225": "06:30"}}})
    idx = pd.DatetimeIndex(pd.to_datetime(["2024-01-04", "2024-01-05", "2024-01-08"]))  # jue, vie, lun
    # Tokio: 4 (jue), 5 (vie), 9 (mar; el lunes 8 fue festivo en Japón)
    close = pd.DataFrame({"close": [100.0, 101.0, 103.0]},
                         index=pd.to_datetime(["2024-01-04", "2024-01-05", "2024-01-09"]))
    close.to_parquet(tmp_path / "N225.parquet")
    df, rep = clean._asia_overnight(idx, tmp_path)
    r = df["asia_n225_ret"]
    # jue 4: la sesión posterior es el vie 5 (<= día de ejecución vie 5) -> log(101/100)
    assert r.loc["2024-01-04"] == pytest.approx(np.log(101 / 100))
    # vie 5: el flujo se ejecuta el lunes 8, pero Tokio no abrió hasta el martes 9 -> no disponible
    assert np.isnan(r.loc["2024-01-05"])
    # lun 8: ejecución el martes 9 y Tokio cerró el 9 -> log(103/101)
    assert r.loc["2024-01-08"] == pytest.approx(np.log(103 / 101))


def test_holm_adjustment():
    from src.evaluation.compare import holm_adjusted
    adj = holm_adjusted({"a": 0.01, "b": 0.04, "c": 0.30, "d": float("nan")})
    assert adj["a"] == pytest.approx(0.04) and adj["b"] == pytest.approx(0.12)
    assert adj["c"] == pytest.approx(0.60) and adj["d"] == 1.0
    assert all(adj[k] >= v for k, v in {"a": 0.01, "b": 0.04, "c": 0.30}.items())


def test_stack_falls_back_to_hist_mean_without_history(monkeypatch):
    from src.models import blockc
    monkeypatch.setattr(blockc, "horizons", lambda: [5])
    idx = pd.bdate_range("2000-01-03", periods=300)
    rng = np.random.default_rng(1)
    y = (rng.uniform(size=300) < 0.55).astype(float)
    rows = [pd.DataFrame({"date": idx, "pred": np.full(300, 0.55) if m == "hist_mean" else rng.uniform(0.3, 0.7, 300),
                          "y": y, "end_date": idx + pd.Timedelta(days=7), "fold": idx.year.astype(str),
                          "horizon": 5, "task": "clf", "model": m}) for m in ("hist_mean", "logistic", "xgboost")]
    out = blockc.stack_candidates(pd.concat(rows, ignore_index=True))
    st = out[0]
    np.testing.assert_allclose(st["pred"].values, 0.55)  # < 750 muestras pasadas: baseline


def test_nowcast_dist_formula(tmp_path, monkeypatch):
    """P(subida en h) = Φ((m1 + (h-1)·deriva) / (exp(logvol_HAR)·sqrt(h/252)))."""
    from scipy.stats import norm
    from src.models import blockd
    idx = pd.bdate_range("2010-01-04", periods=5)
    rows = []
    for h, task, model, pred in ((1, "reg", "xgboost", 0.004), (1, "reg", "hist_mean", 0.0003),
                                 (5, "clf", "hist_mean", 0.58)):
        rows.append(pd.DataFrame({"date": idx, "pred": pred, "y": 1.0, "end_date": idx + pd.Timedelta(days=7),
                                  "fold": "2010", "horizon": h, "task": task, "model": model}))
    long = pd.concat(rows, ignore_index=True)
    risk = pd.DataFrame({"date": idx, "pred": np.log(0.16), "horizon": 5, "target": "vol", "model": "har"})
    (tmp_path / "backtest").mkdir()
    risk.to_parquet(tmp_path / "backtest" / "risk_oos.parquet")
    monkeypatch.setattr(blockd, "path", lambda key: tmp_path)
    monkeypatch.setattr(blockd, "horizons", lambda: [1, 5])
    out = blockd.nowcast_dist_candidates(long)
    expected = norm.cdf((0.004 + 4 * 0.0003) / (0.16 * np.sqrt(5 / 252)))
    np.testing.assert_allclose(out[0]["pred"].values, expected, rtol=1e-9)
