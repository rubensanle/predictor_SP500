"""Monitorización: salud de los datos, deriva de distribución y degradación del modelo.

Estados: ok | warning | critical. Si algún control es crítico, `predictions_allowed` = False y la
aplicación deja de mostrar predicciones nuevas (muestra la última válida con un aviso).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.inference.registry import PredictionRegistry
from src.utils.config import get_config, path
from src.utils.io import append_jsonl, read_json, read_parquet, utc_now_str, write_json
from src.utils.market_calendar import asia_session_expected, last_completed_session, sessions_between

CRITICAL_INPUTS = ["GSPC_close", "VIX_close"]
IMPORTANT_INPUTS = ["TNX_close", "IRX_close", "SPY_volume", "DXY_close"]


def _check(name: str, status: str, message: str, **details) -> dict:
    return {"name": name, "status": status, "message": message, "details": details}


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index entre una referencia y una muestra reciente."""
    e, a = expected[~np.isnan(expected)], actual[~np.isnan(actual)]
    if len(e) < 100 or len(a) < 20:
        return np.nan
    qs = np.unique(np.quantile(e, np.linspace(0, 1, bins + 1)))
    if len(qs) < 3:
        return np.nan
    qs[0], qs[-1] = -np.inf, np.inf
    pe = np.histogram(e, qs)[0] / len(e)
    pa = np.histogram(a, qs)[0] / len(a)
    pe, pa = np.clip(pe, 1e-4, None), np.clip(pa, 1e-4, None)
    return float(np.sum((pa - pe) * np.log(pa / pe)))


def check_freshness(now_utc=None) -> list[dict]:
    out = []
    last_obs = read_json(path("data_processed") / "last_observation.json")
    if not last_obs:
        return [_check("freshness", "critical", "No hay datos procesados")]
    expected = last_completed_session(now_utc)
    last = pd.Timestamp(last_obs["last_session_in_data"])
    lag = sessions_between(last, expected)
    max_lag = int(get_config()["monitoring"]["max_staleness_sessions"])
    status = "ok" if lag == 0 else ("warning" if lag <= max_lag else "critical")
    out.append(_check("freshness", status, f"Último dato {last.date()}; última sesión cerrada {expected.date()} "
                                           f"({lag} sesiones de retraso)", lag=lag, expected=str(expected.date())))
    for col, crit in [(c, True) for c in CRITICAL_INPUTS] + [(c, False) for c in IMPORTANT_INPUTS]:
        d = last_obs["columns"].get(col)
        if d is None:
            out.append(_check(f"input_{col}", "critical" if crit else "warning", f"Serie {col} no disponible"))
            continue
        lag_c = sessions_between(pd.Timestamp(d), last)
        if lag_c == 0:
            continue
        st = "warning" if lag_c <= 2 else ("critical" if crit else "warning")
        out.append(_check(f"input_{col}", st, f"{col}: última observación real {d} ({lag_c} sesiones antes del "
                                              "último dato del índice; se rellena hacia delante)", lag=lag_c))
    return out


def check_ingestion() -> list[dict]:
    summ = read_json(path("data_raw") / "last_ingestion.json")
    if not summ:
        return [_check("ingestion", "warning", "No hay registro de la última ingesta")]
    errs = [r for r in summ["results"] if r["status"] == "error"]
    skipped = [r["series_id"] for r in summ["results"] if r["status"] == "skipped"]
    out = []
    crit = [r for r in errs if r["series_id"] in ("GSPC", "VIX")]
    if crit:
        out.append(_check("ingestion", "critical", "Fallo de descarga en series críticas: " +
                          ", ".join(r["series_id"] for r in crit)))
    elif errs:
        out.append(_check("ingestion", "warning", "Fallos de descarga (no críticos): " +
                          ", ".join(r["series_id"] for r in errs)))
    else:
        out.append(_check("ingestion", "ok", f"Última ingesta {summ['finished_at_utc']}: {summ['n_ok']} series ok"))
    if skipped:
        out.append(_check("optional_sources", "ok", "Fuentes opcionales omitidas: " + ", ".join(skipped)))
    return out


def check_anomalies(data: pd.DataFrame) -> list[dict]:
    sigma = float(get_config()["monitoring"]["extreme_return_sigma"])
    r = np.log(data["close"]).diff().dropna()
    scale = 1.4826 * r.abs().rolling(250, min_periods=60).median().shift(1)
    z = (r / scale).iloc[-1]
    if abs(z) > sigma:
        return [_check("anomaly", "warning", f"Movimiento extremo en la última sesión ({r.iloc[-1]:.2%}, "
                                             f"{z:.1f} desviaciones robustas). Verifique el dato.", z=float(z))]
    return [_check("anomaly", "ok", f"Último retorno {r.iloc[-1]:.2%} ({z:.1f} desv. robustas)")]


def check_drift(data: pd.DataFrame, features: list[str], recent: int = 60) -> list[dict]:
    """Cambio de distribución y rango de validación.

    - Rango: proporción de variables cuyo valor ACTUAL está fuera de los percentiles 0,5-99,5 % de todo
      el histórico de entrenamiento (situación no vista al validar).
    - Deriva: PSI de las últimas `recent` sesiones frente al histórico completo. Como muchas variables son
      muy persistentes, se usa la MEDIANA del PSI (no el recuento) para el aviso.
    """
    mcfg = get_config()["monitoring"]
    train_start = pd.Timestamp(get_config()["validation"]["train_start"])
    hist = data[(data.index >= train_start) & (data.index < data.index[-recent])]
    cur = data.tail(recent)
    last = data.iloc[-1]
    feats = [f for f in features if f in data and hist[f].notna().sum() > 250]
    out_of_range = {}
    for f in feats:
        lo, hi = np.nanquantile(hist[f], [0.005, 0.995])
        v = last[f]
        if pd.notna(v) and (v < lo or v > hi):
            out_of_range[f] = float(v)
    scores = {f: psi(hist[f].values.astype(float), cur[f].values.astype(float)) for f in feats}
    scores = {k: v for k, v in scores.items() if not np.isnan(v)}
    med = float(np.median(list(scores.values()))) if scores else np.nan
    top = dict(sorted(scores.items(), key=lambda kv: -kv[1])[:8])
    # Referencia: el mismo estadístico calculado en ventanas históricas (cada ~6 meses desde 2000).
    ref_meds = []
    for end in data.index[(data.index >= "2000-01-01")][::126][:-1]:
        pos = data.index.get_loc(end)
        h_ = data.iloc[:pos - recent]
        h_ = h_[h_.index >= train_start]
        c_ = data.iloc[pos - recent:pos]
        vals = [psi(h_[f].values.astype(float), c_[f].values.astype(float)) for f in feats]
        vals = [v for v in vals if not np.isnan(v)]
        if vals:
            ref_meds.append(np.median(vals))
    pct_rank = float((np.array(ref_meds) < med).mean()) if ref_meds and not np.isnan(med) else np.nan
    share_oor = len(out_of_range) / max(len(feats), 1)
    checks = []
    st = "warning" if share_oor > 0.10 else "ok"
    msg = (f"{len(out_of_range)}/{len(feats)} variables del modelo fuera del rango histórico (p0,5-p99,5)")
    if out_of_range:
        msg += ": " + ", ".join(list(out_of_range)[:6])
    if st == "warning":
        msg += ". El mercado está en una situación poco frecuente en la validación: interprete con cautela"
    checks.append(_check("validation_range", st, msg, out_of_range=out_of_range))
    st2 = "warning" if (not np.isnan(pct_rank) and pct_rank > 0.95) else "ok"
    checks.append(_check("drift", st2, f"Deriva de distribución: PSI mediano {med:.2f} en las últimas {recent} "
                                       f"sesiones, percentil {pct_rank:.0%} de su historia (aviso si > 95 %)",
                         top_psi=top, psi_median=med, historical_percentile=pct_rank))
    return checks


def check_degradation(validation_log_loss: dict[int, float]) -> list[dict]:
    reg = PredictionRegistry()
    live = reg.live_metrics()
    min_n = int(get_config()["monitoring"]["min_live_evaluated_for_degradation"])
    out = []
    for h, m in live.items():
        n = m.get("n_evaluated", 0)
        ref = validation_log_loss.get(h)
        if n < min_n or ref is None:
            out.append(_check(f"degradation_h{h}", "ok", f"h={h}: {n} predicciones evaluadas en vivo (< {min_n}: "
                                                         "insuficiente para medir degradación)", n=n))
            continue
        # Umbral: log loss en vivo más de 0,05 nats por encima de la validación.
        st = "warning" if m["log_loss"] > ref + 0.05 else "ok"
        out.append(_check(f"degradation_h{h}", st, f"h={h}: log loss en vivo {m['log_loss']:.4f} vs validación "
                                                   f"{ref:.4f} (n={n})", n=n))
    return out


def check_asia(data: pd.DataFrame) -> list[dict]:
    """Si algún modelo en producción usa la sesión asiática, debe estar disponible para la última sesión."""
    prod = read_json(path("models") / "production.json")
    meta = read_json(path("models") / prod["version"] / "metadata.json", {}) if prod else {}
    nowcast_h = [h for h, m in meta.get("horizons", {}).items() if m.get("nowcast")]
    if not nowcast_h:
        return []
    if "asia_mean_ret" in data and pd.notna(data["asia_mean_ret"].iloc[-1]):
        return [_check("asia_session", "ok", "Sesión asiática posterior al último cierre disponible")]
    if not asia_session_expected(data.index[-1]):
        return [_check("asia_session", "ok", "Sin sesión asiática posterior al último cierre por festivo: las "
                                             "estimaciones se calculan sin ella")]
    return [_check("asia_session", "warning",
                   "La sesión asiática posterior al último cierre aún no está disponible: las estimaciones de "
                   f"h={','.join(nowcast_h)} se calculan sin ella (ejecute el flujo después de las 08:00 de Madrid)")]


def check_model_age() -> list[dict]:
    prod = read_json(path("models") / "production.json")
    if not prod:
        return [_check("model", "critical", "No hay modelo en producción")]
    meta = read_json(path("models") / prod["version"] / "metadata.json", {})
    last = pd.Timestamp(meta.get("last_data_date", "1900-01-01"))
    age = (pd.Timestamp.today() - last).days
    st = "ok" if age <= 400 else "warning"
    return [_check("model", st, f"Modelo {prod['version']} entrenado con datos hasta {last.date()} ({age} días)",
                   version=prod["version"])]


def run_health_checks(now_utc=None, features: list[str] | None = None) -> dict:
    checks = []
    checks += check_ingestion()
    checks += check_freshness(now_utc)
    ds_path = path("data_processed") / "dataset.parquet"
    if ds_path.exists():
        data = read_parquet(ds_path)
        checks += check_anomalies(data)
        checks += check_asia(data)
        if features:
            checks += check_drift(data, features)
    checks += check_model_age()
    summary = read_json(path("reports") / "metrics_summary.json", {})
    val_ll = {}
    for h, hs in summary.get("horizons", {}).items():
        c = summary["selection"][h]["clf_candidate"]
        val_ll[int(h)] = (hs.get("validation", {}).get("clf", {}).get(c) or {}).get("log_loss")
    checks += check_degradation(val_ll)
    worst = "critical" if any(c["status"] == "critical" for c in checks) else (
        "warning" if any(c["status"] == "warning" for c in checks) else "ok")
    report = {"generated_at_utc": utc_now_str(), "status": worst, "predictions_allowed": worst != "critical",
              "checks": checks}
    mon_dir = path("reports") / "monitoring"
    mon_dir.mkdir(parents=True, exist_ok=True)
    write_json(report, mon_dir / "health.json")
    append_jsonl({"generated_at_utc": report["generated_at_utc"], "status": worst,
                  "n_warning": sum(c["status"] == "warning" for c in checks),
                  "n_critical": sum(c["status"] == "critical" for c in checks)}, mon_dir / "health_history.jsonl")
    return report
