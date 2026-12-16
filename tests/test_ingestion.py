"""Tests de ingesta: parseo de proveedores, reintentos, almacén bruto inmutable y control de cambios."""
from __future__ import annotations

import json
import os

import pandas as pd
import pytest
import requests

from src.ingestion import base, cboe, epu, fomc, fred, yahoo


def test_parse_cboe_ohlc_and_single_column():
    ohlc = b"DATE,OPEN,HIGH,LOW,CLOSE\n01/02/1990,17.24,17.24,17.24,17.24\n01/03/1990,18.19,18.19,18.19,18.19\n"
    df = cboe.parse_cboe_csv(ohlc)
    assert list(df.columns) == ["open", "high", "low", "close"]
    assert df.index[0] == pd.Timestamp("1990-01-02")
    single = b"DATE,SKEW\n01/02/1990,126.09\nbad,1\n01/03/1990,123.34\n"
    df2 = cboe.parse_cboe_csv(single)
    assert list(df2.columns) == ["close"] and len(df2) == 2


def test_parse_epu():
    content = b"day,month,year,daily_policy_index\n1,1,1985,103.83\n2,1,1985,296.43\n"
    df = epu.parse_epu_csv(content)
    assert df.loc["1985-01-02", "epu"] == pytest.approx(296.43)


def test_fred_params_use_initial_release_and_parse():
    p = fred.build_params("CPIAUCSL", "alfred", "KEY")
    assert p["output_type"] == 4 and p["realtime_start"] == "1776-07-04"
    payload = {"count": 3, "observations": [
        {"realtime_start": "2020-02-13", "realtime_end": "2020-03-10", "date": "2020-01-01", "value": "258.8"},
        {"realtime_start": "2020-03-11", "realtime_end": "2020-04-09", "date": "2020-02-01", "value": "."},
        {"realtime_start": "2020-04-10", "realtime_end": "2020-05-11", "date": "2020-03-01", "value": "258.1"}]}
    df = fred.parse_observations(payload, "alfred")
    assert df.loc["2020-01-01", "realtime_start"] == pd.Timestamp("2020-02-13")
    assert pd.isna(df.loc["2020-02-01", "value"])  # '.' = sin dato


def test_fred_skipped_without_key(monkeypatch, tmp_path):
    monkeypatch.delenv("FRED_API_KEY", raising=False)
    res = fred.fetch_series("UNRATE", base.RawStore(tmp_path))
    assert res.status == "skipped"


def test_fomc_parsers():
    assert fomc.parse_historical_heading("January 31-February 1 Meeting - 1995") == pd.Timestamp("1995-02-01")
    assert fomc.parse_historical_heading("Jul/Aug 31-1 Meeting - 2018") == pd.Timestamp("2018-08-01")
    assert fomc.parse_historical_heading("March 28 Meeting - 1995") == pd.Timestamp("1995-03-28")
    assert fomc.parse_historical_heading("January 13 Conference Call - 1995") is None
    html = """<div class="panel panel-default"><div class="panel-heading"><h4>2026 FOMC Meetings</h4></div>
      <div class="fomc-meeting"><div class="fomc-meeting__month">Apr/May</div><div class="fomc-meeting__date">28-1*</div></div>
      <div class="fomc-meeting"><div class="fomc-meeting__month">June</div><div class="fomc-meeting__date">16-17</div></div>
      <div class="fomc-meeting"><div class="fomc-meeting__month">August</div><div class="fomc-meeting__date">5 (unscheduled)</div></div>
    </div>"""
    assert fomc.parse_current_page(html) == [pd.Timestamp("2026-05-01"), pd.Timestamp("2026-06-17")]


def test_yahoo_normalize_removes_timezone():
    idx = pd.DatetimeIndex(["2024-01-02 00:00", "2024-01-03 00:00"], tz="America/New_York")
    raw = pd.DataFrame({"Open": [1, 2], "High": [1, 2], "Low": [1, 2], "Close": [1, 2], "Adj Close": [1, 2],
                        "Volume": [10, 20]}, index=idx)
    df = yahoo.normalize(raw)
    assert df.index.tz is None and list(df.columns) == ["open", "high", "low", "close", "adj_close", "volume"]


def _bars(dates, closes):
    idx = pd.DatetimeIndex(pd.to_datetime(dates), name="Date")
    opens = [100.0] * len(dates)
    return pd.DataFrame({"Adj Close": closes, "Close": closes, "High": opens, "Low": opens, "Open": opens,
                         "Volume": [1] * len(dates)}, index=idx)


def test_yahoo_refills_last_bar_without_close(monkeypatch):
    # Caso real del 16/12/2026: la petición hasta hoy trae el 15/12 sin cierre; pedido solo, sí lo trae.
    calls = []

    def fake_download(symbol, start, end=None):
        calls.append((symbol, start, end))
        return _bars([start], [6893.46])

    monkeypatch.setattr(yahoo, "_download", fake_download)
    raw = _bars(["2026-12-11", "2026-12-14", "2026-12-15"], [7066.17, 6984.58, float("nan")])
    out, filled = yahoo.refill_missing_closes(raw, "^GSPC")
    assert filled == ["2026-12-15"] and calls == [("^GSPC", "2026-12-15", "2026-12-16")]
    assert out.loc["2026-12-15", "Close"] == 6893.46 and out.loc["2026-12-15", "Adj Close"] == 6893.46
    assert out.loc["2026-12-14", "Close"] == 6984.58 and raw["Close"].isna().sum() == 1  # no muta la entrada


def test_yahoo_refill_leaves_gap_if_still_missing(monkeypatch):
    monkeypatch.setattr(yahoo, "_download", lambda symbol, start, end=None: _bars([start], [float("nan")]))
    raw = _bars(["2026-12-14", "2026-12-15"], [6984.58, float("nan")])
    out, filled = yahoo.refill_missing_closes(raw, "^GSPC")
    assert filled == [] and pd.isna(out.loc["2026-12-15", "Close"])
    complete = _bars(["2026-12-14", "2026-12-15"], [6984.58, 6893.46])
    monkeypatch.setattr(yahoo, "_download", lambda *a, **k: pytest.fail("no debe pedir nada"))
    assert yahoo.refill_missing_closes(complete, "^GSPC")[1] == []


def test_retries_then_raises(monkeypatch):
    monkeypatch.setattr(base.time, "sleep", lambda s: None)
    calls = {"n": 0}

    def flaky():
        calls["n"] += 1
        raise requests.ConnectionError("boom")

    with pytest.raises(base.IngestionError):
        base.with_retries(flaky, max_retries=3, backoff=0.01, what="x")
    assert calls["n"] == 3

    calls["n"] = 0

    def client_error():
        calls["n"] += 1
        raise base.ClientError("HTTP 404")

    with pytest.raises(base.IngestionError):
        base.with_retries(client_error, max_retries=3, backoff=0.01)
    assert calls["n"] == 1  # los 4xx no se reintentan


def test_raw_store_is_immutable_and_traceable(tmp_path):
    store = base.RawStore(tmp_path)
    p1 = store.save_snapshot("cboe", "VIX", b"DATE,CLOSE\n", "csv", url="https://x?api_key=SECRET")
    p2 = store.save_snapshot("cboe", "VIX", b"DATE,CLOSE\n1", "csv", url=None)
    assert p1 != p2 and p1.exists() and p2.exists()
    lines = [json.loads(x) for x in (tmp_path / "manifest.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 2 and "SECRET" not in lines[0]["url"] and len(lines[0]["sha256"]) == 64


def test_merge_into_interim_dedup_and_revision_log(tmp_path, monkeypatch):
    monkeypatch.setattr(base, "interim_path", lambda prov, sid: tmp_path / prov / f"{sid}.parquet")
    store = base.RawStore(tmp_path / "raw")
    idx = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-03"])
    first = pd.DataFrame({"close": [1.0, 2.0, 2.5]}, index=idx)
    out, n_rev = base.merge_into_interim("yahoo", "T", first, store)
    assert len(out) == 2 and out.loc["2024-01-03", "close"] == 2.5 and n_rev == 0
    second = pd.DataFrame({"close": [2.6, 3.0]}, index=pd.to_datetime(["2024-01-03", "2024-01-04"]))
    out, n_rev = base.merge_into_interim("yahoo", "T", second, store)
    assert list(out["close"]) == [1.0, 2.6, 3.0] and n_rev == 1
    changes = (tmp_path / "raw" / "source_changes.jsonl").read_text(encoding="utf-8")
    assert "value_revision" in changes


def test_rate_limiter_counts_calls():
    lim = base.RateLimiter(max_calls=1000, period=60)
    for _ in range(5):
        lim.wait()
    assert len(lim.calls) == 5


@pytest.mark.skipif(os.environ.get("RUN_NETWORK_TESTS") != "1", reason="requiere red (RUN_NETWORK_TESTS=1)")
def test_live_cboe_download(tmp_path, monkeypatch):
    monkeypatch.setattr(base, "interim_path", lambda prov, sid: tmp_path / prov / f"{sid}.parquet")
    monkeypatch.setattr(cboe, "merge_into_interim",
                        lambda *a, **k: base.merge_into_interim(*a, **k))
    res = cboe.fetch_series("VIX", base.RawStore(tmp_path))
    assert res.status == "ok" and res.rows > 9000
