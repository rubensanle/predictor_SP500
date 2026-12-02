"""Limpieza, validación y alineación temporal de las series.

Entrada:  data/interim/<proveedor>/<serie>.parquet  (consolidado, sin modificar valores)
Salida:   data/processed/market_panel.parquet       (series de mercado alineadas a sesiones del SPX)
          data/processed/macro_pit.parquet          (macro point-in-time por sesión; si hay FRED)
          data/processed/epu.parquet, fomc.parquet  (familias experimentales)
          data/processed/last_observation.json      (última observación real de cada columna)
          reports/data_quality.json                 (diagnóstico completo + tratamientos)

Reglas de tratamiento (documentadas en docs/DATA_QUALITY_REPORT.md):
  1. Fechas duplicadas -> se conserva la última descarga.
  2. Fechas futuras o sesión en curso sin cerrar -> se eliminan (periodo incompleto).
  3. Precios <= 0 -> NaN (excepto rendimientos de bonos, que pueden ser ~0 o negativos).
  4. OHLC inconsistente (high < max(open, close), etc.) -> high/low a NaN en esa fila.
  5. Movimientos extremos -> se MARCAN pero se conservan (pueden ser reales).
  6. Alineación al calendario del SPX con relleno hacia delante limitado (max_ffill_sessions);
     cada relleno queda contabilizado.
  7. Macro: cada observación solo es utilizable desde la sesión SIGUIENTE a su primera publicación.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.ingestion.base import interim_path
from src.preprocessing import quality as q
from src.utils.config import get_config, get_sources, path
from src.utils.io import dataframe_hash, read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger
from src.utils.market_calendar import last_completed_session

log = get_logger(__name__)

YIELD_SERIES = {"IRX", "FVX", "TNX", "TYX"}
# Campos que se conservan en el panel por serie.
FIELDS = {
    "GSPC": ["open", "high", "low", "close", "volume"],
    "SPY": ["close", "adj_close", "volume"],
}
ETF_LIKE = {"HYG", "LQD", "IEF", "TIP", "RSP", "XLK", "XLF", "XLE", "XLV", "XLY", "XLP", "XLI", "XLB", "XLU",
            "TLT", "EEM", "IVE", "IVW"}


def _clean_market_series(provider: str, sid: str, df: pd.DataFrame, last_session: pd.Timestamp,
                         sigma: float) -> tuple[pd.DataFrame, dict]:
    rep: dict = {"provider": provider, "series_id": sid}
    raw_rows, raw_dups = q.raw_duplicates(provider, sid)
    rep["raw_rows_last_snapshot"] = raw_rows
    rep["raw_duplicated_dates"] = raw_dups
    rep["interim_rows"] = int(len(df))
    rep["missing_pct_interim"] = q.missing_pct(df)
    rep["invalid_dates"] = q.invalid_dates(df)
    transforms: list[str] = []
    removed: dict[str, int] = {}

    df = df[~df.index.duplicated(keep="last")].sort_index()
    incomplete = df.index > last_session
    if incomplete.any():
        removed["incomplete_or_future_session"] = int(incomplete.sum())
        transforms.append(f"Eliminadas {int(incomplete.sum())} filas posteriores a la última sesión cerrada "
                          f"({last_session.date()}): sesión en curso o fecha futura")
        df = df[~incomplete]

    price_cols = [c for c in q.PRICE_COLS if c in df.columns]
    if sid not in YIELD_SERIES and price_cols:
        nonpos = (df[price_cols] <= 0)
        n_nonpos = int(nonpos.any(axis=1).sum())
        if n_nonpos:
            df[price_cols] = df[price_cols].mask(nonpos)
            transforms.append(f"{n_nonpos} filas con precio <= 0 puestas a NaN (no se puede usar logaritmo)")
        rep["non_positive_rows"] = n_nonpos

    ohlc = q.ohlc_inconsistencies(df)
    rep["ohlc_inconsistencies"] = ohlc
    if ohlc and any(ohlc.values()):
        o, h, l, c = (df[k] for k in ("open", "high", "low", "close"))
        bad = (h < np.maximum(o, c) - 1e-9) | (l > np.minimum(o, c) + 1e-9) | (h < l - 1e-9)
        df.loc[bad, ["high", "low"]] = np.nan
        transforms.append(f"{int(bad.sum())} filas con OHLC inconsistente: high/low puestos a NaN")

    if "close" not in df.columns:
        raise ValueError(f"{sid} sin columna close")
    no_close = df["close"].isna()
    if no_close.any():
        removed["missing_close"] = int(no_close.sum())
        df = df[~no_close]
        transforms.append(f"Eliminadas {int(no_close.sum())} filas sin precio de cierre")

    if provider in ("yahoo", "cboe") and sid not in {"GOLD", "OIL", "COPPER", "DXY"}:
        rep["calendar_check"] = q.calendar_gaps(df)
    else:
        rep["calendar_check"] = {"note": "Mercado con calendario propio (futuros/divisas); se alinea al SPX"}
    ext = q.extreme_moves(df["close"], sigma=sigma) if sid not in YIELD_SERIES else \
        pd.DataFrame({"log_return": pd.Series(dtype=float), "robust_z": pd.Series(dtype=float)})
    rep["extreme_moves_flagged"] = int(len(ext))
    rep["extreme_moves_examples"] = [f"{d.date()}: {r:.2%}" for d, r in ext["log_return"].tail(5).items()]
    rep["stale_runs_5plus"] = q.stale_runs(df["close"])
    rep["unit_breaks_years"] = q.unit_breaks(df["close"])
    rep["valid_rows"] = int(len(df))
    rep["removed"] = removed
    rep["transformations"] = transforms
    rep.update(q.series_summary(df))
    return df, rep


def _align(panel_index: pd.DatetimeIndex, s: pd.Series, limit: int) -> tuple[pd.Series, dict]:
    """Alinea `s` al índice de sesiones con relleno hacia delante limitado."""
    s = s[~s.index.duplicated(keep="last")]
    not_in_index = int((~s.index.isin(panel_index)).sum())
    reindexed = s.reindex(panel_index.union(s.index)).sort_index()
    filled = reindexed.ffill(limit=limit).reindex(panel_index)
    direct = s.reindex(panel_index)
    first_valid = s.first_valid_index()
    n_filled = int((filled.notna() & direct.isna()).sum())
    after_start = panel_index >= first_valid if first_valid is not None else np.zeros(len(panel_index), bool)
    n_missing = int((filled.isna() & after_start).sum())
    return filled, {"dates_outside_spx_calendar": not_in_index, "ffilled": n_filled,
                    "missing_after_start": n_missing}


def _macro_pit(panel_index: pd.DatetimeIndex) -> tuple[pd.DataFrame | None, dict]:
    """Construye variables macro point-in-time (sin sesgo de revisiones)."""
    out = {}
    report = {}
    for sid, spec in get_sources()["fred"]["series"].items():
        p = interim_path("fred", sid)
        if not p.exists():
            report[sid] = {"status": "missing (sin FRED_API_KEY o descarga fallida)"}
            continue
        df = read_parquet(p).sort_index()
        df = df[df["value"].notna()]
        if spec["mode"] == "latest" and spec.get("frequency") == "monthly":
            # Media mensual (p. ej. Moody's): solo conocida tras el fin de mes + retraso de publicación.
            s = df["value"]
            avail = s.index + pd.offsets.MonthEnd(0) + pd.Timedelta(days=int(spec.get("release_lag_days", 7)))
            al = pit_align(pd.DataFrame({"level": s}), pd.Series(avail, index=s.index), panel_index)
            out[f"{sid}_level"] = al["level"]
            report[sid] = {"status": "ok", "mode": "latest_monthly", "rows": int(len(s)),
                           "lag": f"fin de mes + {spec.get('release_lag_days', 7)} días"}
            continue
        if spec["mode"] == "latest":
            s = df["value"]
            aligned = s.reindex(panel_index.union(s.index)).sort_index().ffill(limit=5).reindex(panel_index)
            out[f"{sid}_level"] = aligned.shift(1)  # publicado en FRED al día siguiente
            report[sid] = {"status": "ok", "mode": "latest", "rows": int(len(s)), "lag_sessions": 1}
            continue
        freq = spec.get("frequency", "monthly")
        n_year = 12 if freq == "monthly" else 52
        n_short = 3 if freq == "monthly" else 4
        derived = pd.DataFrame(index=df.index)
        derived["level"] = df["value"]
        derived["chg_short"] = df["value"].diff(n_short)
        derived["yoy"] = df["value"].pct_change(n_year, fill_method=None)
        # La fila de la observación m solo es conocida cuando se publica m (las anteriores ya lo estaban).
        derived["available"] = df["realtime_start"]
        derived = derived.sort_values("available")
        # Disponible desde la sesión SIGUIENTE a la publicación (criterio conservador).
        sess = pd.Series(panel_index, index=panel_index)
        next_session_pos = panel_index.searchsorted(derived["available"].values, side="right")
        valid = next_session_pos < len(panel_index)
        derived = derived[valid]
        derived["usable_from"] = panel_index[next_session_pos[valid]]
        derived["obs_date"] = derived.index
        derived = derived.sort_values(["usable_from", "obs_date"])
        # Solo se avanza en el tiempo: una publicación tardía de una observación antigua no sustituye
        # a una observación más reciente ya conocida.
        derived = derived[derived["obs_date"] >= derived["obs_date"].cummax()]
        derived = derived.drop_duplicates("usable_from", keep="last").set_index("usable_from")
        aligned = derived.reindex(sess.index, method="ffill")
        for col in ("level", "chg_short", "yoy"):
            out[f"{sid}_{col}"] = aligned[col]
        out[f"{sid}_age_days"] = (panel_index - pd.DatetimeIndex(aligned["obs_date"])).days
        report[sid] = {"status": "ok", "mode": "alfred_first_release", "rows": int(len(df)),
                       "first_publication": str(df["realtime_start"].min().date()),
                       "last_publication": str(df["realtime_start"].max().date())}
    if not out:
        return None, report
    return pd.DataFrame(out, index=panel_index), report


def pit_align(values: pd.DataFrame, available: pd.Series, panel_index: pd.DatetimeIndex) -> pd.DataFrame:
    """Alinea observaciones con fecha de disponibilidad a las sesiones: cada fila es utilizable desde la
    sesión ESTRICTAMENTE posterior a `available`. Solo se avanza en el tiempo (nunca se vuelve a una
    observación anterior). Devuelve las columnas de `values` por sesión + `obs_date`."""
    df = values.copy()
    df["available"] = pd.to_datetime(available.values)
    df["obs_date"] = df.index
    pos = panel_index.searchsorted(df["available"].values, side="right")
    keep = pos < len(panel_index)
    df = df[keep]
    df["usable_from"] = panel_index[pos[keep]]
    df = df.sort_values(["usable_from", "obs_date"])
    df = df[df["obs_date"] >= df["obs_date"].cummax()]
    df = df.drop_duplicates("usable_from", keep="last").set_index("usable_from")
    return df.drop(columns=["available"]).reindex(panel_index, method="ffill")


def _positioning_pit(panel_index: pd.DatetimeIndex) -> tuple[pd.DataFrame | None, dict]:
    """COT (CFTC) y deuda en margen (FINRA), transformados en su frecuencia y alineados point-in-time."""
    out, rep = {}, {}
    p = interim_path("cftc", "COT_SP500")
    if p.exists():
        cot = read_parquet(p).sort_index()
        net = (cot["noncomm_long"] - cot["noncomm_short"]) / cot["open_interest"]
        vals = pd.DataFrame({"net": net,
                             "z156": (net - net.rolling(156, min_periods=104).mean()) /
                                     net.rolling(156, min_periods=104).std(),
                             "chg4": net - net.shift(4)}, index=cot.index)
        al = pit_align(vals, cot["release_date"], panel_index)
        out.update({"cot_nc_net_pct": al["net"], "cot_nc_net_z_156w": al["z156"], "cot_nc_net_chg_4w": al["chg4"]})
        out["cot_age_days"] = (panel_index - pd.DatetimeIndex(al["obs_date"])).days
        rep["COT"] = {"status": "ok", "reports": int(len(cot)), "first": str(cot.index.min().date()),
                      "last": str(cot.index.max().date()), "lag": "sesión siguiente a fecha + 3 días (viernes)"}
    else:
        rep["COT"] = {"status": "missing"}
    p = interim_path("finra", "MARGIN_DEBT")
    if p.exists():
        m = read_parquet(p).sort_index()
        lm = np.log(m["margin_debt"])
        vals = pd.DataFrame({"yoy": lm - lm.shift(12), "chg3": lm - lm.shift(3)}, index=m.index)
        al = pit_align(vals, m["release_date"], panel_index)
        out.update({"margin_debt_yoy": al["yoy"], "margin_debt_chg_3m": al["chg3"]})
        rep["MARGIN_DEBT"] = {"status": "ok", "months": int(len(m)), "first": str(m.index.min().date()),
                              "last": str(m.index.max().date()), "lag": "fin de mes + 50 días (conservador)"}
    else:
        rep["MARGIN_DEBT"] = {"status": "missing"}
    if not out:
        return None, rep
    return pd.DataFrame(out, index=panel_index), rep


def _asia_overnight(panel_index: pd.DatetimeIndex, intl_dir) -> tuple[pd.DataFrame | None, dict]:
    """Retorno de cada mercado asiático en su primera sesión POSTERIOR al cierre de EE. UU. en t.

    Solo se usa si esa sesión cerró antes de la ejecución del flujo diario (siguiente día laborable a las
    09:00 de Madrid): el dato está disponible en el momento de predecir, pero NO al cierre de t. Las
    predicciones que lo usan son, por tanto, estimaciones hechas antes de la apertura de Nueva York.
    """
    markets = get_sources().get("asia_overnight", {}).get("markets", {})
    out, rep = {}, {}
    run_date = (pd.Series(panel_index, index=panel_index) + pd.offsets.BDay(1)).values
    for m in markets:
        p = intl_dir / f"{m}.parquet"
        if not p.exists():
            rep[m] = {"status": "missing"}
            continue
        close = read_parquet(p)["close"].sort_index()
        dates = close.index.values
        prev_pos = np.searchsorted(dates, panel_index.values, side="right") - 1
        next_pos = prev_pos + 1
        valid = (prev_pos >= 0) & (next_pos < len(dates))
        nxt = dates[np.minimum(next_pos, len(dates) - 1)]
        ok = valid & (nxt <= run_date)
        ret = np.full(len(panel_index), np.nan)
        ret[ok] = np.log(close.values[next_pos[ok]] / close.values[prev_pos[ok]])
        out[f"asia_{m.lower()}_ret"] = ret
        since = panel_index >= pd.Timestamp("1991-01-01")
        rep[m] = {"status": "ok", "coverage_since_1991": round(float(np.isfinite(ret[since]).mean()), 3)}
    if not out:
        return None, rep
    df = pd.DataFrame(out, index=panel_index)
    df["asia_mean_ret"] = df.mean(axis=1, skipna=True)
    return df, rep


def _valuation_pit(panel_index: pd.DatetimeIndex) -> tuple[pd.DataFrame | None, dict]:
    """Valoraciones de Shiller (beneficios a 10 años, beneficios y dividendos a 12 meses) point-in-time.

    El dato del mes m se usa desde el fin del mes m + `publication_lag_months` (beneficios interpolados y estimados
    al final del fichero). El IPC se usa con 2 meses de retraso. Si el fichero deja de actualizarse, las variables
    pasan a NaN cuando el último dato utilizable tiene más de `max_staleness_months` meses de antigüedad extra.
    """
    p = interim_path("shiller", "SHILLER")
    if not p.exists():
        return None, {"SHILLER": {"status": "missing"}}
    cfg = get_sources()["shiller"]
    lag = int(cfg.get("publication_lag_months", 6))
    stale = int(cfg.get("max_staleness_months", 15))
    m = read_parquet(p).sort_index()
    m = m[m["earnings"].notna() & m["cpi"].notna()]
    real_e = m["earnings"] / m["cpi"]
    e10 = real_e.rolling(120, min_periods=120).mean() * m["cpi"]   # media real de 10 años, en dólares del mes m
    vals = pd.DataFrame({"shiller_e10": e10, "shiller_e12": m["earnings"], "shiller_d12": m["dividend"]},
                        index=m.index)
    avail = m.index + pd.offsets.MonthEnd(lag)
    al = pit_align(vals, pd.Series(avail, index=m.index), panel_index)
    age = (panel_index - pd.DatetimeIndex(al["obs_date"])).days
    too_old = np.asarray(age) > (lag + stale) * 31
    out = al[["shiller_e10", "shiller_e12", "shiller_d12"]].copy()
    out[too_old] = np.nan
    out["shiller_age_days"] = np.where(too_old, np.nan, age)
    cpi = read_parquet(p)["cpi"].dropna()
    cpi_yoy = pd.DataFrame({"shiller_cpi_yoy": cpi.pct_change(12, fill_method=None)}, index=cpi.index)
    al_cpi = pit_align(cpi_yoy, pd.Series(cpi.index + pd.offsets.MonthEnd(2), index=cpi.index), panel_index)
    out["shiller_cpi_yoy"] = al_cpi["shiller_cpi_yoy"]
    rep = {"SHILLER": {"status": "ok", "months": int(len(m)), "first": str(m.index.min().date()),
                       "last_earnings": str(m.index.max().date()),
                       "lag": f"fin de mes + {lag} meses (beneficios/dividendos), 2 meses (IPC)",
                       "nan_after": str(panel_index[too_old].min().date()) if too_old.any() else None}}
    return out, rep


def _sentiment_pit(panel_index: pd.DatetimeIndex) -> tuple[pd.DataFrame | None, dict]:
    """AAII (inversores particulares) y Livingston (economistas), alineados point-in-time."""
    out, rep = {}, {}
    p = interim_path("aaii", "AAII_SENTIMENT")
    if p.exists():
        a = read_parquet(p).sort_index()
        bb = a["bullish"] - a["bearish"]
        vals = pd.DataFrame({"bull_bear": bb, "bull_bear_ma8": bb.rolling(8, min_periods=6).mean(),
                             "bullish": a["bullish"],
                             "bull_bear_z52": (bb - bb.rolling(52, min_periods=40).mean()) /
                             bb.rolling(52, min_periods=40).std()}, index=a.index)
        al = pit_align(vals, pd.Series(a.index), panel_index)  # publicado el jueves: utilizable el viernes
        for c in vals.columns:
            out[f"aaii_{c}"] = al[c]
        rep["AAII"] = {"status": "ok", "surveys": int(len(a)), "first": str(a.index.min().date()),
                       "last": str(a.index.max().date())}
    p = interim_path("livingston", "LIVINGSTON_SP500")
    if p.exists():
        lv = read_parquet(p).sort_index()
        vals = pd.DataFrame({"exp_12m": lv["fcst_12m"] / lv["base_level"] - 1,
                             "exp_6m": lv["fcst_6m"] / lv["base_level"] - 1, "fcst_12m": lv["fcst_12m"]},
                            index=lv.index)
        available = pd.Series(lv.index + pd.offsets.MonthEnd(0))  # resultados publicados durante el mes
        al = pit_align(vals, available, panel_index)
        for c in vals.columns:
            out[f"liv_{c}"] = al[c]
        rep["LIVINGSTON"] = {"status": "ok", "surveys": int(len(lv)), "first": str(lv.index.min().date()),
                             "last": str(lv.index.max().date())}
    if not out:
        return None, rep
    return pd.DataFrame(out, index=panel_index), rep


def build_processed(now_utc: pd.Timestamp | None = None) -> dict:
    cfg = get_config()
    sources = get_sources()
    limit = int(cfg["data"]["max_ffill_sessions"])
    sigma = float(cfg["monitoring"]["extreme_return_sigma"])
    last_session = last_completed_session(now_utc)
    reports: dict = {"generated_at_utc": utc_now_str(), "last_completed_session": str(last_session.date()),
                     "series": {}, "alignment": {}}

    target_id = cfg["target"]["price_series"]
    gspc_raw = read_parquet(interim_path("yahoo", target_id))
    gspc, rep = _clean_market_series("yahoo", target_id, gspc_raw, last_session, sigma)
    reports["series"][target_id] = rep
    panel_index = pd.DatetimeIndex(gspc.index, name="date")
    panel = pd.DataFrame(index=panel_index)
    for f in FIELDS[target_id]:
        panel[f"{target_id}_{f}"] = gspc[f]
    last_obs = {f"{target_id}_close": str(gspc.index.max().date())}

    series_list = [("yahoo", sid) for sid in sources["yahoo"]["series"] if sid != target_id] + \
                  [("cboe", sid) for sid in sources["cboe"]["series"]]
    for provider, sid in series_list:
        p = interim_path(provider, sid)
        if not p.exists():
            reports["series"][sid] = {"provider": provider, "series_id": sid, "status": "missing"}
            log.warning("Serie %s/%s no disponible: se omite", provider, sid)
            continue
        df, rep = _clean_market_series(provider, sid, read_parquet(p), last_session, sigma)
        reports["series"][sid] = rep
        fields = FIELDS.get(sid, ["close", "adj_close"] if sid in ETF_LIKE else ["close"])
        for f in fields:
            if f not in df.columns:
                continue
            col = f"{sid}_{f}"
            panel[col], reports["alignment"][col] = _align(panel_index, df[f], limit)
            last_obs[col] = str(df[f].dropna().index.max().date())

    # Comprobación cruzada: SPY ajustado vs ^GSPC (deberían moverse casi igual).
    if "SPY_adj_close" in panel:
        reports["cross_checks"] = {"SPY_adj_vs_GSPC": q.cross_check_returns(panel["SPY_adj_close"],
                                                                            panel["GSPC_close"])}
    # Comprobación de unidades de rendimientos (% esperado entre -1 y 20).
    units = {}
    for sid in YIELD_SERIES:
        col = f"{sid}_close"
        if col in panel:
            s = panel[col].dropna()
            units[sid] = {"min": round(float(s.min()), 3), "max": round(float(s.max()), 3),
                          "out_of_range_rows": int(((s < -1) | (s > 20)).sum())}
    reports["yield_units_check"] = units

    proc = path("data_processed")
    write_parquet(panel, proc / "market_panel.parquet")

    macro, macro_rep = _macro_pit(panel_index)
    reports["macro"] = macro_rep
    if macro is not None:
        write_parquet(macro, proc / "macro_pit.parquet")
    elif (proc / "macro_pit.parquet").exists():
        (proc / "macro_pit.parquet").unlink()

    epu_p = interim_path("epu", "EPU")
    if epu_p.exists():
        epu = read_parquet(epu_p)["epu"]
        # Un índice diario basado en recuento de noticias no puede repetir el mismo valor 5+ días:
        # esas rachas se consideran datos congelados/provisionales de la fuente y pasan a NaN.
        run_id = epu.ne(epu.shift()).cumsum()
        run_len = epu.groupby(run_id).transform("size")
        frozen = (run_len >= 5) & epu.notna()
        frozen_dates = epu.index[frozen]
        epu = epu.mask(frozen)
        aligned = epu.reindex(panel_index.union(epu.index)).sort_index().ffill(limit=3).reindex(panel_index)
        # El índice del día d se publica el día d+1: se desplaza una sesión.
        write_parquet(pd.DataFrame({"epu": aligned.shift(1)}), proc / "epu.parquet")
        last_valid = epu.last_valid_index()
        reports["epu"] = {"status": "ok", "rows": int(len(epu)), "last_date": str(epu.index.max().date()),
                          "last_valid_date": str(last_valid.date()) if last_valid is not None else None,
                          "frozen_values_set_to_nan": int(frozen.sum()),
                          "frozen_ranges": (f"{frozen_dates.min().date()}..{frozen_dates.max().date()}"
                                            if len(frozen_dates) else None),
                          "lag_sessions": 1}
        if frozen.any():
            log.warning("EPU: %d valores congelados (rachas >= 5 iguales) puestos a NaN (%s)", int(frozen.sum()),
                        reports["epu"]["frozen_ranges"])
    fomc_p = interim_path("fomc", "FOMC")
    if fomc_p.exists():
        fomc = read_parquet(fomc_p)
        write_parquet(fomc, proc / "fomc.parquet")
        per_year = fomc.groupby(fomc.index.year).size()
        reports["fomc"] = {"status": "ok", "meetings": int(len(fomc)), "first": str(fomc.index.min().date()),
                           "last": str(fomc.index.max().date()),
                           "years_with_atypical_count": {int(k): int(v) for k, v in per_year.items()
                                                         if v < 7 or v > 9}}

    pos, pos_rep = _positioning_pit(panel_index)
    reports["positioning"] = pos_rep
    if pos is not None:
        write_parquet(pos, proc / "positioning.parquet")

    # Índices internacionales (solo experimento de panel): limpieza individual en su propio calendario.
    intl_dir = proc / "intl"
    intl_dir.mkdir(parents=True, exist_ok=True)
    reports["intl"] = {}
    for sid in sources["yahoo"].get("intl_series", {}):
        p = interim_path("yahoo", sid)
        if not p.exists():
            reports["intl"][sid] = {"status": "missing"}
            continue
        raw = read_parquet(p)
        # Calendario propio: se eliminan fechas futuras y la sesión de hoy solo se conserva si ya cerró
        # (los mercados asiáticos cierran antes de las 07:00 UTC; el resto no se usa en tiempo real).
        now = pd.Timestamp.now(tz="UTC").tz_localize(None) if now_utc is None else \
            pd.Timestamp(now_utc).tz_convert("UTC").tz_localize(None)
        asia_set = set(sources.get("asia_overnight", {}).get("markets", {}))
        extra = pd.Timedelta(days=1) if (sid in asia_set and now.hour >= 7) else pd.Timedelta(0)
        raw = raw[raw.index < now.normalize() + extra]
        raw = raw[~raw.index.duplicated(keep="last")].sort_index()
        raw = raw[raw["close"] > 0]
        write_parquet(raw[["close"]], intl_dir / f"{sid}.parquet")
        reports["intl"][sid] = {"status": "ok", "rows": int(len(raw)), "first": str(raw.index.min().date()),
                                "last": str(raw.index.max().date())}

    asia, asia_rep = _asia_overnight(panel_index, intl_dir)
    reports["asia_overnight"] = asia_rep
    if asia is not None:
        write_parquet(asia, proc / "asia_overnight.parquet")
    val, val_rep = _valuation_pit(panel_index)
    reports["valuation"] = val_rep
    if val is not None:
        write_parquet(val, proc / "valuation.parquet")
    sent, sent_rep = _sentiment_pit(panel_index)
    reports["sentiment"] = sent_rep
    if sent is not None:
        write_parquet(sent, proc / "sentiment.parquet")

    data_version = dataframe_hash(panel)[:12]
    reports["data_version"] = data_version
    reports["panel"] = {"rows": int(len(panel)), "columns": int(panel.shape[1]),
                        "first_date": str(panel.index.min().date()), "last_date": str(panel.index.max().date())}
    write_json({"data_version": data_version, "last_session_in_data": str(panel.index.max().date()),
                "generated_at_utc": utc_now_str(), "columns": last_obs}, proc / "last_observation.json")
    write_json(reports, path("reports") / "data_quality.json")
    log.info("Panel procesado: %d filas x %d columnas, versión %s, última sesión %s", len(panel), panel.shape[1],
             data_version, panel.index.max().date())
    return reports
