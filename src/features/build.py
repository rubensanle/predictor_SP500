"""Construcción del dataset de modelado (features + targets) a partir del panel procesado.

Salida: data/processed/dataset.parquet y reports/feature_catalog.json.
El dataset contiene TODAS las sesiones (también las últimas, sin target) para poder predecir.
"""
from __future__ import annotations

import pandas as pd

from src.features import engineering as fe
from src.features.catalog import FAMILY_DESCRIPTIONS, catalog
from src.targets.targets import make_targets, zero_return_stats
from src.utils.config import get_config, horizons, path
from src.utils.io import dataframe_hash, read_json, read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger

log = get_logger(__name__)

TARGET_PREFIXES = ("ret_", "up_", "end_date_")


def compute_features(panel: pd.DataFrame, macro: pd.DataFrame | None = None, epu: pd.Series | None = None,
                     fomc: pd.DatetimeIndex | None = None, positioning: pd.DataFrame | None = None,
                     asia: pd.DataFrame | None = None, sentiment: pd.DataFrame | None = None,
                     valuation: pd.DataFrame | None = None, hmm_cache=None) -> pd.DataFrame:
    base = fe.price_trend_oscillators_volatility(panel)
    parts = [
        base,
        fe.implied_vol(panel, base["rv_20"]),
        fe.rates_fx_indices(panel),
        fe.commodities_credit_breadth_sectors(panel),
        fe.calendar_features(panel.index),
        fe.fomc_features(panel.index, fomc),
        fe.uncertainty_features(epu, panel.index),
        fe.macro_features(macro, panel.index),
        fe.positioning_features(positioning, panel.index),
        fe.asia_features(asia, panel.index),
        fe.sentiment_features(sentiment, panel["GSPC_close"], panel.index),
        # Ronda 5
        fe.technical_ext(panel),
        fe.long_term(panel),
        fe.vol_ext(panel, base),
        fe.regime_features(panel, base),
        fe.hmm_features(panel, cache_path=hmm_cache),
        fe.calendar_window_features(panel.index, fomc),
        fe.valuation_features(valuation, panel),
        fe.macro_ext_features(macro, panel),
        fe.cross_asset_ext(panel),
    ]
    feats = pd.concat(parts, axis=1)
    feats = feats.replace([float("inf"), float("-inf")], float("nan"))
    return feats


def load_processed() -> tuple:
    proc = path("data_processed")
    panel = read_parquet(proc / "market_panel.parquet")
    macro = read_parquet(proc / "macro_pit.parquet") if (proc / "macro_pit.parquet").exists() else None
    epu = read_parquet(proc / "epu.parquet")["epu"] if (proc / "epu.parquet").exists() else None
    fomc = read_parquet(proc / "fomc.parquet").index if (proc / "fomc.parquet").exists() else None
    pos = read_parquet(proc / "positioning.parquet") if (proc / "positioning.parquet").exists() else None
    asia = read_parquet(proc / "asia_overnight.parquet") if (proc / "asia_overnight.parquet").exists() else None
    sent = read_parquet(proc / "sentiment.parquet") if (proc / "sentiment.parquet").exists() else None
    val = read_parquet(proc / "valuation.parquet") if (proc / "valuation.parquet").exists() else None
    return panel, macro, epu, fomc, pos, asia, sent, val


def hmm_cache_path():
    return path("data_processed") / "hmm_params.json"


def feature_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if not c.startswith(TARGET_PREFIXES) and c not in ("close",)]


def build_dataset() -> dict:
    cfg = get_config()
    panel, macro, epu, fomc, pos, asia, sent, val = load_processed()
    feats = compute_features(panel, macro, epu, fomc, pos, asia, sent, val, hmm_cache=hmm_cache_path())
    tg = make_targets(panel["GSPC_close"], horizons(), int(cfg["target"]["zero_return_class"]))
    data = pd.concat([feats, tg], axis=1)
    data["close"] = panel["GSPC_close"]
    start = pd.Timestamp(cfg["data"]["start_date"])
    data = data[data.index >= start]
    out = path("data_processed") / "dataset.parquet"
    write_parquet(data, out)
    # Instantánea pequeña para la app en despliegues sin el dataset completo (p. ej. Streamlit Cloud).
    snap_cols = ["close", "vix_level", "rv_20", "dist_sma200", "ret_20d", "ret_60d"]
    write_parquet(data[snap_cols].tail(400), path("data_processed") / "app_snapshot.parquet")

    feat_cols = feature_columns(data)
    cat = catalog()
    coverage = {}
    for c in feat_cols:
        s = data[c]
        fv = s.first_valid_index()
        coverage[c] = {"first_valid": str(fv.date()) if fv is not None else None,
                       "missing_pct_since_1991": round(float(s[s.index >= "1991-01-01"].isna().mean() * 100), 2)}
    catalog_out = {
        "generated_at_utc": utc_now_str(),
        "data_version": read_json(path("data_processed") / "last_observation.json", {}).get("data_version"),
        "dataset_version": dataframe_hash(data)[:12],
        "families": FAMILY_DESCRIPTIONS,
        "features": {c: {**cat[c].to_dict(), **coverage[c]} for c in feat_cols if c in cat},
        "targets": zero_return_stats(tg[tg.index >= start], horizons()),
    }
    write_json(catalog_out, path("reports") / "feature_catalog.json")
    log.info("Dataset: %d filas, %d features, versión %s", len(data), len(feat_cols), catalog_out["dataset_version"])
    return catalog_out
