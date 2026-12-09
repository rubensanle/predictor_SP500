"""Fiabilidad histórica de las predicciones publicadas (categorías para el Panel y el asistente).

Separa tres conceptos que no deben confundirse:
- **probabilidad**: lo que el modelo estima hoy (p. ej. P(subida) = 0,58);
- **fiabilidad histórica**: cómo se han comportado fuera de muestra las probabilidades que emite ESTE modelo
  (discriminación, calibración, estabilidad entre años y tamaño de la muestra);
- **incertidumbre**: la dispersión de resultados posibles (rango del 80 %, volatilidad prevista), que existe aunque el
  modelo sea fiable.

Criterios (fijados en `configs/config.yaml` → `reliability` antes de calcularlos):
- Fiabilidad alta: AUC con límite inferior del IC ≥ 0,60, ECE ≤ 0,03, AUC > 0,5 en ≥ 75 % de los años, n_eff ≥ 100.
- Fiabilidad moderada: límite inferior del IC > 0,52, AUC ≥ 0,55, ECE ≤ 0,05, ≥ 60 % de los años, n_eff ≥ 50.
- Evidencia insuficiente: n_eff < 30.  Resto: Fiabilidad limitada.
n_eff = n / h (las ventanas de h sesiones se solapan, así que n observaciones diarias no son n datos independientes).
El IC del AUC es por bootstrap de bloques móviles (bloque = max(2h, 20) sesiones) para respetar esa dependencia.
El acierto direccional se informa pero NO decide la categoría: depende de la tendencia del mercado.

El histórico en vivo (predicciones oficiales vencidas) se muestra siempre; con al menos `min_live_for_category`
evaluaciones puede rebajar un nivel si su AUC o su ECE muestran deterioro.

Lee la tabla OOS local (no se publica) y escribe solo agregados en `reports/assistant/reliability.json`.
"""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src.evaluation.metrics import expected_calibration_error, reliability_table
from src.evaluation.stats_tests import block_bootstrap_ci
from src.utils.config import get_config, horizons, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json

log = logging.getLogger(__name__)

CATEGORIES = ("Fiabilidad alta", "Fiabilidad moderada", "Fiabilidad limitada", "Evidencia insuficiente")
_DOWN = {"Fiabilidad alta": "Fiabilidad moderada", "Fiabilidad moderada": "Fiabilidad limitada"}
_RISK_MAP = {"Alta": "Fiabilidad alta", "Moderada": "Fiabilidad moderada", "Baja": "Fiabilidad limitada"}


def _cfg() -> dict:
    return get_config().get("reliability", {})


def _auc(p, y) -> float:
    y = np.asarray(y)
    if len(np.unique(y)) < 2:
        return float("nan")
    return float(roc_auc_score(y, p))


def direction_stats(p: np.ndarray, y: np.ndarray, dates: pd.Series, h: int, cfg: dict | None = None) -> dict:
    """Métricas fuera de muestra de una serie de probabilidades de subida."""
    cfg = cfg or _cfg()
    p, y = np.asarray(p, float), np.asarray(y, float)
    dates = pd.to_datetime(pd.Series(dates)).reset_index(drop=True)
    m = ~(np.isnan(p) | np.isnan(y))
    p, y, dates = p[m], y[m].astype(int), dates[m].reset_index(drop=True)
    n = int(len(y))
    out: dict = {"h": int(h), "n": n, "n_eff": round(n / max(h, 1), 1)}
    if n == 0:
        return out
    alpha = 1 - float(cfg.get("ci_level", 0.90))
    block = max(2 * h, 20)
    auc = _auc(p, y)
    lo, hi = block_bootstrap_ci(lambda idx: _auc(p[idx], y[idx]), n, block,
                                n_boot=int(cfg.get("bootstrap_reps", 1000)), seed=42, alpha=alpha)
    years = []
    for yr, idx in pd.Series(range(n)).groupby(dates.dt.year):
        ii = idx.to_numpy()
        if len(ii) >= 50 and len(np.unique(y[ii])) == 2:
            years.append({"year": int(yr), "n": int(len(ii)), "auc": round(_auc(p[ii], y[ii]), 4)})
    pc = np.clip(p, 1e-6, 1 - 1e-6)
    rel = reliability_table(p, y, 10)
    out.update({
        "period": [str(dates.min().date()), str(dates.max().date())],
        "auc": round(auc, 4), "auc_ci": [round(lo, 4), round(hi, 4)], "ci_level": 1 - alpha, "block_sessions": block,
        "ece": round(expected_calibration_error(p, y), 4),
        "brier": round(float(np.mean((p - y) ** 2)), 5),
        "log_loss": round(float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc))), 5),
        "accuracy": round(float(np.mean((p > 0.5) == (y == 1))), 4),
        "observed_up_rate": round(float(y.mean()), 4),
        "mean_prob": round(float(p.mean()), 4),
        "prob_spread_p10_p90": [round(float(np.quantile(p, 0.10)), 4), round(float(np.quantile(p, 0.90)), 4)],
        "years": years,
        "share_years_auc_gt_05": round(float(np.mean([r["auc"] > 0.5 for r in years])), 3) if years else None,
        "calibration_bins": [{k: (None if pd.isna(v) else round(float(v), 4)) for k, v in r.items()}
                             for r in rel.to_dict("records") if r["n"] > 0],
    })
    return out


def classify(st: dict, cfg: dict | None = None) -> tuple[str, list[str]]:
    """Categoría y criterios que cumple o no (en lenguaje llano, sin referencias a otros modelos)."""
    cfg = cfg or _cfg()
    n_eff = st.get("n_eff", 0) or 0
    if n_eff < float(cfg.get("min_n_eff_any", 30)) or st.get("auc") is None or np.isnan(st.get("auc", np.nan)):
        return "Evidencia insuficiente", [f"Muestra efectiva de unas {n_eff:.0f} observaciones independientes: "
                                          "demasiado pequeña para juzgar la fiabilidad."]
    auc, (lo, hi), ece = st["auc"], st["auc_ci"], st["ece"]
    share = st.get("share_years_auc_gt_05") or 0.0
    hi_c, mo_c = cfg.get("high", {}), cfg.get("moderate", {})
    level = int(round(st.get("ci_level", 0.9) * 100))

    high_ok = (lo >= hi_c.get("auc_ci_low", 1) and ece <= hi_c.get("max_ece", 0)
               and share >= hi_c.get("min_share_years", 1) and n_eff >= hi_c.get("min_n_eff", 1e9))
    mod_ok = (lo > mo_c.get("auc_ci_low", 1) and auc >= mo_c.get("min_auc", 1) and ece <= mo_c.get("max_ece", 0)
              and share >= mo_c.get("min_share_years", 1) and n_eff >= mo_c.get("min_n_eff", 1e9))
    cat = "Fiabilidad alta" if high_ok else "Fiabilidad moderada" if mod_ok else "Fiabilidad limitada"

    ci = f"AUC {es(auc, 2)} (IC {level} % {es(lo, 2)}–{es(hi, 2)})"
    if lo > 0.5 and auc >= mo_c.get("min_auc", 0.55):
        disc = (f"Capacidad de discriminación demostrada: {ci}; las probabilidades más altas han ido seguidas de "
                "subidas con más frecuencia que las bajas.")
    elif lo > 0.5:
        disc = (f"Discriminación positiva pero débil: {ci}; las probabilidades más altas han acertado algo más a "
                "menudo, con una ventaja pequeña.")
    elif hi < 0.5:
        disc = (f"Discriminación desfavorable: {ci}; en este periodo las variaciones de la probabilidad no han "
                "anticipado la dirección.")
    else:
        disc = (f"Discriminación no demostrada: {ci}, compatible con no distinguir mejor que el azar los periodos de "
                "subida y de bajada.")
    calib = (f"Calibración {'buena' if ece <= mo_c.get('max_ece', 0.05) else 'mejorable'}: desviación media entre "
             f"probabilidad emitida y frecuencia observada (ECE) de {es(ece * 100, 1)} puntos.")
    stab = (f"Estabilidad: AUC por encima de 0,5 en el {share * 100:.0f} % de los {len(st.get('years', []))} años "
            "evaluados.")
    out = [disc, calib, stab]
    spread = st.get("prob_spread_p10_p90")
    if spread:
        out.append(f"La probabilidad emitida se ha movido normalmente entre el {spread[0] * 100:.0f} % y el "
                   f"{spread[1] * 100:.0f} %" + ("; apenas varía, así que refleja sobre todo la frecuencia histórica de "
                                                "subidas en este plazo." if spread[1] - spread[0] < 0.06 else "."))
    if st.get("h", 1) > 1:
        out.append(f"Muestra: {st['n']} predicciones diarias desde {st['period'][0][:4]}, equivalentes a unas "
                   f"{n_eff:.0f} independientes porque los plazos se solapan.")
    else:
        out.append(f"Muestra: {st['n']} predicciones diarias desde {st['period'][0][:4]}.")
    return cat, out


def es(x: float, d: int = 2) -> str:
    """Número con coma decimal (texto en español)."""
    return f"{x:.{d}f}".replace(".", ",")


def live_stats(df: pd.DataFrame, h: int, cfg: dict | None = None) -> dict:
    """Histórico en vivo: predicciones oficiales vencidas a ese plazo."""
    cfg = cfg or _cfg()
    if df is None or df.empty:
        return {"n": 0}
    g = df[(df["horizon"] == h) & (df["status"] == "evaluated")]
    if "official" in g.columns:
        g = g[g["official"].astype(bool)]
    g = g.dropna(subset=["prob_up", "realized_return"])
    if g.empty:
        return {"n": 0}
    p = g["prob_up"].to_numpy(float)
    y = (g["realized_return"].to_numpy(float) > 0).astype(int)
    out = {"n": int(len(g)), "first": str(g["as_of_date"].min()), "last": str(g["as_of_date"].max()),
           "hits": int(((p > 0.5) == (y == 1)).sum()), "observed_up_rate": round(float(y.mean()), 4),
           "mean_prob": round(float(p.mean()), 4), "brier": round(float(np.mean((p - y) ** 2)), 5)}
    if "expected_return" in g.columns:
        e = g["expected_return"].to_numpy(float)
        r = g["realized_return"].to_numpy(float)
        out["mean_abs_return_error"] = round(float(np.nanmean(np.abs(r - e))), 5)
    if "in_range" in g.columns and g["in_range"].notna().any():
        out["range_coverage"] = round(float(g["in_range"].dropna().astype(float).mean()), 4)
        out["range_n"] = int(g["in_range"].notna().sum())
    if len(g) >= int(cfg.get("min_live_for_category", 30)):
        out["auc"] = round(_auc(p, y), 4)
        out["ece"] = round(expected_calibration_error(p, y), 4)
    return out


def apply_live(cat: str, live: dict, cfg: dict | None = None) -> tuple[str, str | None]:
    cfg = cfg or _cfg()
    rule = cfg.get("live_downgrade", {"auc_at_most": 0.50, "ece_above": 0.10})
    if live.get("n", 0) < int(cfg.get("min_live_for_category", 30)) or cat not in _DOWN:
        return cat, None
    bad = []
    if live.get("auc") is not None and not np.isnan(live["auc"]) and live["auc"] <= rule["auc_at_most"]:
        bad.append(f"AUC en vivo {es(live['auc'], 2)}")
    if live.get("ece") is not None and live["ece"] > rule["ece_above"]:
        bad.append(f"ECE en vivo {es(live['ece'] * 100, 1)} puntos")
    if not bad:
        return cat, None
    return _DOWN[cat], "Rebajada un nivel por deterioro en vivo (" + ", ".join(bad) + f", {live['n']} evaluaciones)."


def return_signal_stats(pred: np.ndarray, y: np.ndarray, h: int, cfg: dict | None = None) -> dict:
    """Capacidad de la rentabilidad esperada para ordenar resultados (correlación de rangos, IC por bloques)."""
    cfg = cfg or _cfg()
    pred, y = np.asarray(pred, float), np.asarray(y, float)
    m = ~(np.isnan(pred) | np.isnan(y))
    pred, y = pred[m], y[m]
    n = len(y)
    if n < 50:
        return {"n": int(n)}
    alpha = 1 - float(cfg.get("ci_level", 0.90))

    def ic(idx):
        return float(pd.Series(pred[idx]).corr(pd.Series(y[idx]), method="spearman"))

    lo, hi = block_bootstrap_ci(ic, n, max(2 * h, 20), n_boot=int(cfg.get("bootstrap_reps", 1000)) // 2, seed=7,
                                alpha=alpha)
    val = ic(np.arange(n))
    if lo > 0:
        txt = "ha ordenado los resultados mejor que el azar de forma consistente"
    elif hi < 0:
        txt = "ha ordenado los resultados al revés de lo esperado en este periodo"
    else:
        txt = "no ha demostrado capacidad para ordenar los resultados (el IC incluye el cero)"
    return {"n": int(n), "rank_corr": round(val, 4), "rank_corr_ci": [round(lo, 4), round(hi, 4)],
            "mean_abs_error": round(float(np.mean(np.abs(y - pred))), 5),
            "sign_agreement": round(float(np.mean(np.sign(pred) == np.sign(y))), 4), "summary": txt}


def _production_series(oos: pd.DataFrame, h: int, sel: dict, start: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    cand = sel.get("clf_candidate")
    model, cal = (cand.split("+") + ["none"])[:2] if cand else (None, None)
    w = oos[(oos["horizon"] == h) & (pd.to_datetime(oos["date"]) >= pd.Timestamp(start))]
    clf = w[(w["task"] == "clf") & (w["model"] == model)]
    col = f"pred_{cal}" if f"pred_{cal}" in clf.columns and clf[f"pred_{cal}"].notna().any() else "pred"
    clf = pd.DataFrame({"date": pd.to_datetime(clf["date"]), "p": clf[col], "y": clf["y"]}).sort_values("date")
    reg = w[(w["task"] == "reg") & (w["model"] == sel.get("reg_model"))]
    reg = pd.DataFrame({"date": pd.to_datetime(reg["date"]), "pred": reg["pred"], "y": reg["y"]}).sort_values("date")
    return clf, reg


def build_prediction_reliability(oos: pd.DataFrame | None = None, registry_df: pd.DataFrame | None = None,
                                 write: bool = True) -> dict:
    cfg = _cfg()
    metrics = read_json(path("reports") / "metrics_summary.json", {})
    risk = read_json(path("reports") / "risk_summary.json", {})
    if oos is None:
        p = path("data_processed") / "backtest" / "oos_predictions.parquet"
        oos = read_parquet(p) if p.exists() else None
    if registry_df is None:
        from src.inference.service import predictions_frame
        registry_df = predictions_frame()
    adopted = read_json(path("models") / "adopted.json", {}) or {}
    start = str(cfg.get("sample_start", "2010-01-01"))
    out = {"generated_at_utc": utc_now_str(), "criteria": {k: cfg.get(k) for k in
                                                          ("high", "moderate", "min_n_eff_any", "ci_level",
                                                           "min_live_for_category", "live_downgrade")},
           "sample_start": start, "horizons": {}}
    for h in horizons():
        sel = metrics.get("selection", {}).get(str(h), {})
        entry: dict = {"clf_candidate": sel.get("clf_candidate"), "reg_model": sel.get("reg_model")}
        if oos is not None and sel:
            clf, reg = _production_series(oos, h, sel, start)
            st = direction_stats(clf["p"].to_numpy(), clf["y"].to_numpy(), clf["date"], h, cfg)
            cat, reasons = classify(st, cfg)
            entry.update({"direction": st, "return_signal": return_signal_stats(reg["pred"], reg["y"], h, cfg)})
        else:
            cat, reasons = "Evidencia insuficiente", ["No hay histórico fuera de muestra disponible."]
        live = live_stats(registry_df, h, cfg)
        final, note = apply_live(cat, live, cfg)
        entry.update({"category_backtest": cat, "category": final, "reasons": reasons + ([note] if note else []),
                      "live": live})
        rk = risk.get("horizons", {}).get(str(h), {})
        entry["risk"] = {k: {"category": _RISK_MAP.get(v.get("confidence"), "Evidencia insuficiente"),
                             "selected": v.get("selected")} for k, v in rk.items() if isinstance(v, dict)}
        entry["adopted_adjustments"] = [e.get("id") for e in adopted.get("entries", [])
                                        if e.get("active") and int(e.get("horizon", -1)) == h]
        out["horizons"][str(h)] = entry
    if write:
        write_json(out, path("assistant_reports") / "reliability.json")
    return out


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    res = build_prediction_reliability()
    for h, e in res["horizons"].items():
        log.info("h=%s %s (backtest: %s)", h, e["category"], e["category_backtest"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
