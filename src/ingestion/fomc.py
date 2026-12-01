"""Calendario de reuniones PROGRAMADAS del FOMC (federalreserve.gov).

Las fechas de las reuniones ordinarias se anuncian con meses de antelación, por lo que usarlas
como variable (p. ej. "sesiones hasta la próxima decisión") no introduce información futura.
Se excluyen las conferencias telefónicas / reuniones no programadas.
La fecha relevante es el último día de la reunión (día del comunicado).
"""
from __future__ import annotations

import re

import pandas as pd
from bs4 import BeautifulSoup

from src.ingestion.base import FetchResult, IngestionError, RawStore, http_get, merge_into_interim, with_retries
from src.utils.config import get_sources
from src.utils.logging_setup import get_logger

log = get_logger(__name__)

MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct",
                                      "nov", "dec"], start=1)}

HIST_RE = re.compile(r"^(?P<m1>[A-Za-z]+)(?:/(?P<m2>[A-Za-z]+))?\s+(?P<d1>\d{1,2})"
                     r"(?:-(?:(?P<m3>[A-Za-z]+)\s+)?(?P<d2>\d{1,2}))?\s+Meeting\s+-\s+(?P<y>\d{4})$")
CUR_DATE_RE = re.compile(r"^(?P<d1>\d{1,2})(?:-(?P<d2>\d{1,2}))?")


def _month(name: str) -> int:
    key = name.strip().lower()[:3]
    if key not in MONTHS:
        raise ValueError(f"Mes no reconocido: {name}")
    return MONTHS[key]


def parse_historical_heading(text: str) -> pd.Timestamp | None:
    """'January 31-February 1 Meeting - 1995' -> 1995-02-01 ; 'Jul/Aug 31-1 Meeting - 2018' -> 2018-08-01."""
    m = HIST_RE.match(text.strip())
    if not m:
        return None
    year = int(m.group("y"))
    end_month = m.group("m3") or m.group("m2") or m.group("m1")
    end_day = int(m.group("d2") or m.group("d1"))
    return pd.Timestamp(year=year, month=_month(end_month), day=end_day)


def parse_historical_page(html: str) -> list[pd.Timestamp]:
    soup = BeautifulSoup(html, "lxml")
    dates = set()
    for el in soup.select("h5, h4, h3, .panel-heading"):
        d = parse_historical_heading(el.get_text(" ", strip=True))
        if d is not None:
            dates.add(d)
    return sorted(dates)


def parse_current_page(html: str) -> list[pd.Timestamp]:
    """Página fomccalendars.htm: paneles '2026 FOMC Meetings' con mes ('Apr/May') y días ('28-29*')."""
    soup = BeautifulSoup(html, "lxml")
    dates = set()
    for panel in soup.select("div.panel.panel-default"):
        head = panel.select_one(".panel-heading")
        ym = re.search(r"(\d{4})\s+FOMC\s+Meetings", head.get_text(" ", strip=True) if head else "")
        if not ym:
            continue
        year = int(ym.group(1))
        for meeting in panel.select(".fomc-meeting"):
            text = meeting.get_text(" ", strip=True).lower()
            if "unscheduled" in text or "notation vote" in text:
                continue
            mo = meeting.select_one(".fomc-meeting__month")
            dd = meeting.select_one(".fomc-meeting__date")
            if not mo or not dd:
                continue
            md = CUR_DATE_RE.match(dd.get_text(" ", strip=True))
            if not md:
                continue
            months = mo.get_text(" ", strip=True).split("/")
            end_month = _month(months[-1])
            end_day = int(md.group("d2") or md.group("d1"))
            dates.add(pd.Timestamp(year=year, month=end_month, day=end_day))
    return sorted(dates)


def fetch(store: RawStore) -> FetchResult:
    cfg = get_sources()["fomc"]
    all_dates: set[pd.Timestamp] = set()
    errors = []
    current_year = pd.Timestamp.today().year
    pages = [("current", cfg["current_url"])] + [
        (str(y), cfg["historical_url"].format(year=y)) for y in range(cfg["first_year"], current_year)]
    for label, url in pages:
        try:
            resp = with_retries(lambda u=url: http_get(u, timeout=60), max_retries=cfg["max_retries"],
                                backoff=cfg["backoff_seconds"], what=f"fomc {label}")
        except IngestionError as exc:
            # Los años recientes aún no tienen página histórica (están en la página actual).
            errors.append(f"{label}: {exc}")
            continue
        parsed = parse_current_page(resp.text) if label == "current" else parse_historical_page(resp.text)
        store.save_snapshot("fomc", f"page_{label}", resp.content, "html", url=url,
                            meta={"rows": len(parsed), "status": "ok"})
        all_dates.update(parsed)
    if not all_dates:
        store.log_failure("fomc", "FOMC", "; ".join(errors))
        return FetchResult("fomc", "FOMC", "error", error="; ".join(errors)[:500])
    df = pd.DataFrame({"scheduled_meeting": 1}, index=pd.DatetimeIndex(sorted(all_dates), name="date"))
    per_year = df.groupby(df.index.year).size()
    odd = per_year[(per_year < 7) | (per_year > 9)]
    if len(odd):
        log.warning("FOMC: años con nº atípico de reuniones programadas: %s", odd.to_dict())
    consolidated, n_rev = merge_into_interim("fomc", "FOMC", df, store, replace=True)
    return FetchResult("fomc", "FOMC", "ok", rows=len(consolidated), first_date=str(consolidated.index.min().date()),
                       last_date=str(consolidated.index.max().date()), revisions=n_rev,
                       extra={"page_errors": len(errors), "meetings_per_year": per_year.to_dict()})
