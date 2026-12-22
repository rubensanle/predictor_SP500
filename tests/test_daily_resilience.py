"""El flujo diario aguanta un corte de red: se repiten las series caídas y el push, y no se pierde EUR/USD."""
from __future__ import annotations

import subprocess

import pandas as pd
import pytest

from scripts import publish_artifacts as pa
from src.ingestion import pipeline as pl
from src.ingestion.base import FetchResult
from src.simulation import market_model as mm


class FakeGit:
    def __init__(self, staged: bool = True, ahead: str = "1", push_failures: int = 0):
        self.staged, self.ahead, self.push_failures = staged, ahead, push_failures
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        self.calls.append(args)
        rc, out, err = 0, "", ""
        if args[0] == "remote":
            out = "origin\n"
        elif args[0] == "diff":
            rc = 1 if self.staged else 0
        elif args[0] == "rev-list":
            out = self.ahead + "\n"
        elif args[0] == "push" and self.push_failures > 0:
            self.push_failures -= 1
            rc, err = 128, "fatal: unable to access: Could not resolve host: github.com"
        return subprocess.CompletedProcess(["git", *args], rc, out, err)

    def count(self, cmd: str) -> int:
        return sum(1 for c in self.calls if c[0] == cmd)


@pytest.fixture
def git(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setenv("SP500_PUBLISH", "1")
    monkeypatch.setattr(pa, "get_config", lambda: None)
    monkeypatch.setattr(pa.time, "sleep", sleeps.append)

    def install(**kw) -> tuple[FakeGit, list[float]]:
        fake = FakeGit(**kw)
        monkeypatch.setattr(pa, "_git", fake)
        return fake, sleeps
    return install


def test_push_retries_until_network_returns(git):
    fake, sleeps = git(push_failures=2)
    assert pa.publish() == 0
    assert fake.count("commit") == 1
    assert fake.count("push") == 3
    assert sleeps == [pa.PUSH_WAIT_S, 2 * pa.PUSH_WAIT_S]


def test_push_gives_up_after_all_attempts(git):
    fake, sleeps = git(push_failures=99)
    assert pa.publish() == 1
    assert fake.count("push") == pa.PUSH_ATTEMPTS
    assert len(sleeps) == pa.PUSH_ATTEMPTS - 1


def test_unpushed_commit_is_pushed_without_new_changes(git):
    fake, _ = git(staged=False, ahead="1")
    assert pa.publish() == 0
    assert fake.count("commit") == 0
    assert fake.count("push") == 1


def test_nothing_to_publish(git):
    fake, _ = git(staged=False, ahead="0")
    assert pa.publish() == 0
    assert fake.count("push") == 0


PREV_FX = {"series": "DEXUSEU (FRED): dólares por euro", "n": 6960, "vol_annualized": 0.0911,
           "corr_with_spx_daily": 0.0704, "last": 1.0841, "last_date": "2026-12-04"}
R = pd.Series([0.001, -0.002], index=pd.to_datetime(["2026-12-09", "2026-12-10"]))


def test_fx_reuses_previous_report_when_fred_fails(monkeypatch):
    monkeypatch.setattr(mm, "fx_eurusd_model", lambda r: None)
    out = mm.fx_with_fallback(R, {"generated_at_utc": "2026-12-10T12:25:21Z", "fx_eurusd": PREV_FX})
    assert {k: out[k] for k in PREV_FX} == PREV_FX
    assert out["reused_from"] == "2026-12-10T12:25:21Z"
    # Un segundo fallo seguido conserva la fecha del informe original, no la del reutilizado.
    again = mm.fx_with_fallback(R, {"generated_at_utc": "2026-12-11T11:53:23Z", "fx_eurusd": out})
    assert again["reused_from"] == "2026-12-10T12:25:21Z"


def test_fx_fresh_or_missing(monkeypatch):
    fresh = {**PREV_FX, "last_date": "2026-12-05"}
    monkeypatch.setattr(mm, "fx_eurusd_model", lambda r: fresh)
    assert mm.fx_with_fallback(R, {"fx_eurusd": PREV_FX}) == fresh
    monkeypatch.setattr(mm, "fx_eurusd_model", lambda r: None)
    assert mm.fx_with_fallback(R, {}) is None
    assert mm.fx_with_fallback(R, None) is None


@pytest.fixture
def second_pass(monkeypatch):
    """Sustituye los tres `fetch_all`: `recovers` son las series que responden en la segunda pasada."""
    calls: list[tuple[str, list[str]]] = []

    def install(*recovers: str):
        def fake(provider):
            def fetch_all(store, mode=None, only=None):
                calls.append((provider, only))
                return [FetchResult(provider, s, "ok" if s in recovers else "error", rows=1) for s in only]
            return fetch_all
        for name in ("yahoo", "cboe", "fred"):
            monkeypatch.setattr(getattr(pl, name), "fetch_all", fake(name))
        return calls
    return install


def test_second_pass_recovers_failed_series(second_pass):
    calls = second_pass("GSPC", "NFCI")
    first = [FetchResult("yahoo", "GSPC", "error"), FetchResult("yahoo", "SPY", "ok", rows=7),
             FetchResult("cboe", "VIX", "ok"), FetchResult("fred", "NFCI", "error"),
             FetchResult("fred", "ICSA", "error"), FetchResult("fred", "DGS10", "skipped"),
             FetchResult("shiller", "SHILLER", "error")]
    out = pl.retry_failed(first, None, "incremental")
    assert calls == [("yahoo", ["GSPC"]), ("fred", ["NFCI", "ICSA"])]
    # Mismo orden y mismas series; solo cambia lo que se ha vuelto a pedir.
    assert [r.series_id for r in out] == [r.series_id for r in first]
    assert [r.status for r in out] == ["ok", "ok", "ok", "ok", "error", "skipped", "error"]
    assert out[1] is first[1]


def test_second_pass_not_needed(second_pass):
    calls = second_pass()
    first = [FetchResult("yahoo", "GSPC", "ok"), FetchResult("fred", "DGS10", "skipped")]
    assert pl.retry_failed(first, None, "incremental") is first
    assert calls == []


def test_second_pass_is_capped_and_keeps_gspc(second_pass):
    calls = second_pass("GSPC")
    first = [FetchResult("yahoo", s, "error") for s in ["GSPC", *(f"S{i}" for i in range(30))]]
    out = pl.retry_failed(first, None, "incremental")
    assert len(calls) == 1 and len(calls[0][1]) == pl.SECOND_PASS_MAX
    assert out[0].status == "ok" and len(out) == len(first)
