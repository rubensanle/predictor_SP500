"""Bloque A: predicción de RIESGO (lo que la evidencia sugiere que sí es predecible).

Para cada horizonte h ∈ {1, 5, 20, 60}:
  1. Volatilidad futura: σ(t,h) = sqrt(media de r² en t+1..t+h)·sqrt(252) (h=1: |r(t+1)|·sqrt(252)).
     Objetivo de regresión: log(max(σ, suelo)). Baselines: media histórica expansiva y persistencia
     (log rv_20 + sesgo medio histórico). Candidatos: HAR (Ridge sobre log rv_5, rv_20, rv_60, VIX) y XGBoost.
  2. Caída fuerte: 1 si R(t,h) < umbral (−2 %, −3 %, −5 %, −10 %). Baseline: frecuencia histórica expansiva.
     Candidatos: logística con variables de volatilidad y XGBoost.
  3. Rango del 80 %: cuantiles 10 % y 90 % de R(t,h). Baseline: cuantiles empíricos expansivos
     (incondicionales). Candidato: μ + σ̂_HAR·z_q, con z_q cuantiles de residuos estandarizados OOS pasados.

Mismo protocolo que el resto del sistema: walk-forward anual con purgado/embargo, ajuste 2000-2009,
selección 2010-2020 (un candidato sustituye al baseline solo si mejora con p DM < 0,10) y test 2021-hoy.

Excepción (`block_a.adopted` en models.yaml): una salida puede fijarse a un candidato que haya cumplido la regla
preregistrada de una ronda de investigación, con autorización del usuario. Hoy, la volatilidad a 60 sesiones usa
`har_long` (ronda 8): el HAR de volatilidad realizada sin VIX entrenado desde 1955, con parámetros congelados.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src.baselines.baselines import historical_mean_predictions
from src.evaluation.metrics import classification_metrics, reliability_table
from src.evaluation.stats_tests import block_bootstrap_ci, diebold_mariano
from src.utils.config import get_config, get_model_config, horizons, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger
from src.validation.splits import yearly_folds
from src.validation.walkforward import run_walk_forward

log = get_logger(__name__)
EPS = 1e-3
VOL_BASELINES = {"hist_mean", "persistence"}
CRASH_BASELINES = {"hist_mean"}
RANGE_BASELINES = {"uncond"}
HAR_LONG = "har_long"


def acfg() -> dict:
    return get_model_config()["block_a"]


def add_risk_columns(data: pd.DataFrame) -> pd.DataFrame:
    """Objetivos de riesgo (futuro) y predictores transformados (pasado). No modifica `data`."""
    d = data.copy()
    floor = float(acfg()["vol_floor"])
    r = np.log(d["close"]).diff()
    r2 = r ** 2
    for h in horizons():
        fwd = r2[::-1].rolling(h, min_periods=h).mean()[::-1].shift(-1)  # media de r² en t+1..t+h
        vol = np.sqrt(fwd * 252)
        d[f"vol_fut_{h}"] = vol
        d[f"logvol_{h}"] = np.log(vol.clip(lower=floor))
        thr = float(acfg()["crash_thresholds"][h])
        d[f"crash_{h}"] = (d[f"ret_{h}"] < thr).astype(float).where(d[f"ret_{h}"].notna())
    for n in (5, 20, 60, 250):
        if f"rv_{n}" in d:
            d[f"log_rv_{n}"] = np.log(d[f"rv_{n}"].clip(lower=floor))
    d["log_vix"] = np.log(d["vix_level"])
    return d


def har_long_cfg() -> dict:
    """HAR de volatilidad realizada entrenado desde 1955 (ronda 8): rasgos, parámetros e inicio congelados."""
    return acfg()["har_long"]


def adoption(target: str, h: int) -> dict | None:
    """Candidato adoptado por la regla preregistrada de una ronda de investigación ({model, by}) o None."""
    a = (acfg().get("adopted") or {}).get(target) or {}
    return a.get(h) or a.get(str(h))


def _grid(kind: str) -> list[dict]:
    c = acfg()
    g = {"har": c["har_grid"], "logit_vol": c["logistic_grid"], "xgboost": c["xgboost_grid"],
         "xgboost_asia": c["xgboost_grid"]}[kind]
    fixed = c["xgboost_fixed"] if kind.startswith("xgboost") else {}
    keys = list(g)
    return [{**fixed, **dict(zip(keys, v))} for v in itertools.product(*(g[k] for k in keys))]


def _core(d: pd.DataFrame, name: str = "core") -> list[str]:
    from src.models.experiments import feature_set
    return feature_set(d, name)


def _candidate_run(d, h, target, model, params, folds) -> pd.DataFrame:
    """OOS de un candidato de volatilidad ('vol') o caída fuerte ('crash')."""
    train_start = get_config()["validation"]["train_start"]
    ycol = f"logvol_{h}" if target == "vol" else f"crash_{h}"
    task = "reg" if target == "vol" else "clf"
    if model == "hist_mean":
        pred = historical_mean_predictions(d[ycol], h, start=train_start)
        return _wrap(d, pred, ycol, h, folds)
    if model == "persistence":
        gap = (d[ycol] - d["log_rv_20"]).where(d.index >= pd.Timestamp(train_start))
        bias = gap.shift(h).expanding(min_periods=250).mean()  # sesgo medio con objetivos ya vencidos
        return _wrap(d, d["log_rv_20"] + bias, ycol, h, folds)
    if model == HAR_LONG:
        c = har_long_cfg()
        return run_walk_forward(d, c["features"], h, task, "linear", c["params"], folds, target_col=ycol,
                                train_start=c["train_start"])
    if model == "har":
        feats, base = acfg()["har_features"], "linear"
    elif model == "logit_vol":
        feats, base = acfg()["crash_logit_features"], "logistic"
    elif model == "xgboost_asia":
        feats, base = _core(d, "core_asia"), "xgboost"
    else:
        feats, base = _core(d), "xgboost"
    return run_walk_forward(d, feats, h, task, base, params, folds, target_col=ycol)


def _wrap(d, pred: pd.Series, ycol: str, h: int, folds) -> pd.DataFrame:
    parts = []
    for fold in folds:
        m = (d.index >= fold.test_start) & (d.index <= fold.test_end)
        parts.append(pd.DataFrame({"pred": pred[m], "fold": fold.label, "train_end": pd.NaT, "n_train": np.nan},
                                  index=d.index[m]))
    out = pd.concat(parts)
    out["y"] = d[ycol].reindex(out.index)
    out["end_date"] = d[f"end_date_{h}"].reindex(out.index)
    out.index.name = "date"
    return out


def _loss(oos: pd.DataFrame, target: str) -> float:
    df = oos[oos["y"].notna() & oos["pred"].notna()]
    if target == "vol":
        return float(np.mean((df["y"] - df["pred"]) ** 2))
    return classification_metrics(df["pred"].values, df["y"].values)["log_loss"]


def pinball(y: np.ndarray, q: np.ndarray, tau: float) -> np.ndarray:
    u = y - q
    return np.maximum(tau * u, (tau - 1) * u)


def _range_candidates(d: pd.DataFrame, h: int, har_oos: pd.DataFrame, folds) -> dict[str, pd.DataFrame]:
    """Rango del 80 %: cuantiles incondicionales expansivos vs escalados por la volatilidad HAR."""
    lo_q, hi_q = acfg()["range_quantiles"]
    train_start = pd.Timestamp(get_config()["validation"]["train_start"])
    y = d[f"ret_{h}"]
    known = y.where(d.index >= train_start).shift(h)
    unc_lo = known.expanding(min_periods=250).quantile(lo_q)
    unc_hi = known.expanding(min_periods=250).quantile(hi_q)
    mu = historical_mean_predictions(y, h, start=train_start)
    sigma = np.exp(har_oos["pred"]) * np.sqrt(h / 252)
    base = pd.DataFrame({"y": y.reindex(har_oos.index), "end_date": har_oos["end_date"], "fold": har_oos["fold"],
                         "mu": mu.reindex(har_oos.index), "sigma": sigma})
    base["u"] = (base["y"] - base["mu"]) / base["sigma"]
    z_lo, z_hi = pd.Series(np.nan, index=base.index), pd.Series(np.nan, index=base.index)
    for fold in sorted(base["fold"].unique()):
        m = (base["fold"] == fold).values
        past = base[(base["end_date"] < base.index[m].min()) & base["u"].notna()]
        if len(past) >= 500:
            z_lo[m], z_hi[m] = np.quantile(past["u"], lo_q), np.quantile(past["u"], hi_q)
        else:  # sin historia suficiente: cuantiles normales
            z_lo[m], z_hi[m] = -1.2816, 1.2816
    out = {}
    for name, lo, hi in (("uncond", unc_lo.reindex(base.index), unc_hi.reindex(base.index)),
                         ("vol_scaled", base["mu"] + base["sigma"] * z_lo, base["mu"] + base["sigma"] * z_hi)):
        out[name] = pd.DataFrame({"q_lo": lo, "q_hi": hi, "y": base["y"], "end_date": base["end_date"],
                                  "fold": base["fold"]})
    return out


def stage_risk(data: pd.DataFrame) -> dict:
    d = add_risk_columns(data)
    v = get_config()["validation"]
    tune_folds = yearly_folds(d.index, v["oos_start"], v["tuning_end"])
    folds = yearly_folds(d.index, v["oos_start"])
    tuning, parts, rng_parts = {}, [], []
    for h in horizons():
        vol_models = ["hist_mean", "persistence", "har", "xgboost", "xgboost_asia"]
        if h in har_long_cfg()["horizons"]:
            vol_models.append(HAR_LONG)  # parámetros congelados en la ronda 8: sin ajuste
        for target, models in (("vol", vol_models),
                               ("crash", ["hist_mean", "logit_vol", "xgboost", "xgboost_asia"])):
            for model in models:
                params = {}
                if model in ("har", "logit_vol", "xgboost", "xgboost_asia"):
                    scores = [(_loss(_candidate_run(d, h, target, model, p, tune_folds), target), p)
                              for p in _grid(model)]
                    sc, params = min(scores, key=lambda x: x[0])
                    tuning[f"{target}|{model}|{h}"] = {"params": params, "tuning_loss": sc}
                oos = _candidate_run(d, h, target, model, params, folds)
                oos["horizon"], oos["target"], oos["model"] = h, target, model
                parts.append(oos.reset_index())
                if target == "vol" and model == "har":
                    har_oos = oos
                log.info("riesgo h=%d %s %-11s n=%d", h, target, model, len(oos))
        for name, r in _range_candidates(d, h, har_oos, folds).items():
            r = r.copy()
            r["horizon"], r["target"], r["model"] = h, "range", name
            rng_parts.append(r.reset_index())
    long = pd.concat(parts + rng_parts, ignore_index=True)
    bt = path("data_processed") / "backtest"
    bt.mkdir(parents=True, exist_ok=True)
    write_parquet(long, bt / "risk_oos.parquet")
    write_json({"generated_at_utc": utc_now_str(), "best": tuning}, path("reports") / "experiments" / "risk_tuning.json")
    summary = evaluate_risk(long)
    from src.evaluation.risk_report import write_risk_report
    write_risk_report(summary, long)
    return summary


def stage_round8(data: pd.DataFrame) -> dict:
    """Añade `har_long` (ronda 8) al backtest de riesgo existente sin repetir el ajuste del resto y reevalúa.

    Idempotente: sustituye las filas previas de `har_long`. La etapa 'risk' completa ya lo incluye."""
    d = add_risk_columns(data)
    v = get_config()["validation"]
    folds = yearly_folds(d.index, v["oos_start"])
    bt = path("data_processed") / "backtest" / "risk_oos.parquet"
    long = read_parquet(bt)
    long = long[long["model"] != HAR_LONG]
    parts = [long]
    for h in har_long_cfg()["horizons"]:
        oos = _candidate_run(d, h, "vol", HAR_LONG, {}, folds)
        oos["horizon"], oos["target"], oos["model"] = h, "vol", HAR_LONG
        parts.append(oos.reset_index())
        log.info("riesgo h=%d vol %s n=%d", h, HAR_LONG, len(oos))
    long = pd.concat(parts, ignore_index=True)
    write_parquet(long, bt)
    summary = evaluate_risk(long)
    from src.evaluation.risk_report import write_risk_report
    write_risk_report(summary, long)
    return summary


# ---------------------------------------------------------------------------------------------
# Evaluación y selección
# ---------------------------------------------------------------------------------------------

def _window(df: pd.DataFrame, name: str) -> pd.DataFrame:
    from src.evaluation.compare import windows
    s, e = windows()[name]
    df = df[df["date"] >= s]
    return df[df["date"] <= e] if e is not None else df


def _wide(long: pd.DataFrame, h: int, target: str, wname: str) -> pd.DataFrame:
    df = _window(long[(long["horizon"] == h) & (long["target"] == target)], wname)
    if target == "range":
        w = df.pivot_table(index="date", columns="model", values=["q_lo", "q_hi"])
        w.columns = [f"{m}|{c}" for c, m in w.columns]
    else:
        w = df.pivot_table(index="date", columns="model", values="pred")
    ref = df.drop_duplicates("date").set_index("date")
    w["y"] = ref["y"].reindex(w.index)
    return w.dropna()


def _confidence_vol(val: dict, test: dict, sel: str) -> str:
    if sel in VOL_BASELINES:
        return "Baja"
    sig = val[sel]["dm_p"] < 0.05 and test[sel]["dm_p"] < 0.05 and test[sel]["r2_vs_ref"] > 0
    return "Alta" if sig else ("Moderada" if test[sel]["r2_vs_ref"] > 0 else "Baja")


def evaluate_risk(long: pd.DataFrame) -> dict:
    max_p = float(get_config()["evaluation"].get("selection_max_dm_pvalue", 0.10))
    out = {"generated_at_utc": utc_now_str(), "horizons": {}}
    for h in horizons():
        hs = {}
        # --- Volatilidad
        res = {}
        for wname in ("validation", "test"):
            w = _wide(long, h, "vol", wname)
            y = w["y"].values
            se = {c: (y - w[c].values) ** 2 for c in w.columns if c != "y"}
            ref = min(VOL_BASELINES & set(se), key=lambda c: se[c].mean()) if wname == "validation" else \
                res["validation"]["ref"]
            tab = {}
            for c, e in se.items():
                dm = diebold_mariano(e, se[ref], h) if c != ref else {"p_value": np.nan}
                tab[c] = {"n": int(len(y)), "mse_log": float(e.mean()), "rmse_log": float(np.sqrt(e.mean())),
                          "r2_vs_ref": float(1 - e.sum() / se[ref].sum()),
                          "r2_vs_hist": float(1 - e.sum() / se["hist_mean"].sum()),
                          "corr": float(np.corrcoef(y, w[c].values)[0, 1]), "dm_p": dm["p_value"]}
            res[wname] = {"ref": ref, "table": tab, "period": [str(w.index.min().date()), str(w.index.max().date())]}
        ref = res["validation"]["ref"]
        tv = res["validation"]["table"]
        sel = ref
        for c in sorted((c for c in tv if c not in VOL_BASELINES), key=lambda c: tv[c]["mse_log"]):
            if tv[c]["mse_log"] < tv[ref]["mse_log"] and tv[c]["dm_p"] < max_p:
                sel = c
                break
        res["rule_selected"] = sel
        ad = adoption("vol", h)
        if ad is not None:
            if ad["model"] not in tv:
                raise ValueError(f"Adopción vol h={h}: '{ad['model']}' no está en el backtest de riesgo "
                                 "(ejecuta la etapa 'risk' o 'round8')")
            sel = ad["model"]
            res["adopted_by"] = ad["by"]
        res["selected"] = sel
        res["confidence"] = _confidence_vol(tv, res["test"]["table"], sel)
        hs["vol"] = res
        # --- Caída fuerte
        res = {}
        for wname in ("validation", "test"):
            w = _wide(long, h, "crash", wname)
            y = w["y"].values
            ll = {c: -(y * np.log(np.clip(w[c].values, EPS, 1 - EPS)) +
                       (1 - y) * np.log(np.clip(1 - w[c].values, EPS, 1 - EPS))) for c in w.columns if c != "y"}
            ref = "hist_mean"
            tab = {}
            block = max(20, 2 * h)
            for c in ll:
                p = w[c].values
                m = classification_metrics(p, y)
                dm = diebold_mariano(ll[c], ll[ref], h) if c != ref else {"p_value": np.nan}
                yi = y.astype(int)
                ci = block_bootstrap_ci(lambda idx: roc_auc_score(yi[idx], p[idx]) if len(np.unique(yi[idx])) == 2
                                        and np.unique(p[idx]).size > 1 else 0.5, len(y), block, 300)
                tab[c] = {"n": int(len(y)), "base_rate": m["base_rate"], "log_loss": m["log_loss"], "brier": m["brier"],
                          "auc": m["roc_auc"], "auc_ci": list(ci), "ece": m["ece"],
                          "d_log_loss": float(ll[c].mean() - ll[ref].mean()), "dm_p": dm["p_value"]}
            res[wname] = {"ref": ref, "table": tab, "period": [str(w.index.min().date()), str(w.index.max().date())]}
        tv, tt = res["validation"]["table"], res["test"]["table"]
        sel = "hist_mean"
        for c in sorted((c for c in tv if c not in CRASH_BASELINES), key=lambda c: tv[c]["log_loss"]):
            if tv[c]["d_log_loss"] < 0 and tv[c]["dm_p"] < max_p:
                sel = c
                break
        res["selected"] = sel
        if sel in CRASH_BASELINES:
            conf = "Baja"
        elif (tv[sel]["dm_p"] < 0.05 and tt[sel]["dm_p"] < 0.05 and tt[sel]["d_log_loss"] < 0 and tt[sel]["ece"] < 0.03):
            conf = "Alta"
        elif tt[sel]["auc_ci"][0] > 0.5 and tt[sel]["ece"] < 0.06 and tt[sel]["d_log_loss"] < 0:
            conf = "Moderada"
        else:
            conf = "Baja"
        res["confidence"] = conf
        wt = _wide(long, h, "crash", "test")
        res["reliability_test"] = reliability_table(wt[sel].values, wt["y"].values).replace({np.nan: None}).to_dict(
            orient="records")
        res["threshold"] = float(acfg()["crash_thresholds"][h])
        hs["crash"] = res
        # --- Rango del 80 %
        lo_q, hi_q = acfg()["range_quantiles"]
        res = {}
        for wname in ("validation", "test"):
            w = _wide(long, h, "range", wname)
            y = w["y"].values
            pl = {}
            tab = {}
            for c in ("uncond", "vol_scaled"):
                lo, hi = w[f"{c}|q_lo"].values, w[f"{c}|q_hi"].values
                pl[c] = pinball(y, lo, lo_q) + pinball(y, hi, hi_q)
                tab[c] = {"n": int(len(y)), "coverage": float(np.mean((y >= lo) & (y <= hi))),
                          "below": float(np.mean(y < lo)), "above": float(np.mean(y > hi)),
                          "mean_width": float(np.mean(hi - lo)), "pinball": float(pl[c].mean())}
            dm = diebold_mariano(pl["vol_scaled"], pl["uncond"], h)
            tab["vol_scaled"]["dm_p"] = dm["p_value"]
            tab["vol_scaled"]["d_pinball_pct"] = float(100 * (pl["vol_scaled"].mean() / pl["uncond"].mean() - 1))
            res[wname] = {"ref": "uncond", "table": tab,
                          "period": [str(w.index.min().date()), str(w.index.max().date())]}
            if wname == "test":
                cov_year = pd.DataFrame({"y": y, "lo": w["vol_scaled|q_lo"].values, "hi": w["vol_scaled|q_hi"].values,
                                         "ulo": w["uncond|q_lo"].values, "uhi": w["uncond|q_hi"].values},
                                        index=w.index)
                res["coverage_by_year"] = {
                    str(yr): {"vol_scaled": float(((g.y >= g.lo) & (g.y <= g.hi)).mean()),
                              "uncond": float(((g.y >= g.ulo) & (g.y <= g.uhi)).mean()), "n": int(len(g))}
                    for yr, g in cov_year.groupby(cov_year.index.year)}
        tv, tt = res["validation"]["table"]["vol_scaled"], res["test"]["table"]["vol_scaled"]
        sel = "vol_scaled" if (tv["d_pinball_pct"] < 0 and tv["dm_p"] < max_p) else "uncond"
        res["selected"] = sel
        cov_ok = abs(res["test"]["table"][sel]["coverage"] - (hi_q - lo_q)) <= 0.05
        if sel == "vol_scaled" and cov_ok and tv["dm_p"] < 0.05 and tt["dm_p"] < 0.05 and tt["d_pinball_pct"] < 0:
            conf = "Alta"
        elif cov_ok:
            conf = "Moderada"
        else:
            conf = "Baja"
        res["confidence"] = conf
        hs["range"] = res
        out["horizons"][str(h)] = hs
        log.info("riesgo h=%d -> vol=%s (%s), caída=%s (%s), rango=%s (%s)", h, hs["vol"]["selected"],
                 hs["vol"]["confidence"], hs["crash"]["selected"], hs["crash"]["confidence"],
                 hs["range"]["selected"], hs["range"]["confidence"])
    write_json(out, path("reports") / "risk_summary.json")
    return out


def risk_tuning() -> dict:
    return read_json(path("reports") / "experiments" / "risk_tuning.json", {}).get("best", {})


# ---------------------------------------------------------------------------------------------
# Producción: entrenamiento con todos los objetivos vencidos y predicción de la última sesión
# ---------------------------------------------------------------------------------------------

def _train_part(d: pd.DataFrame, target: str, model: str, h: int) -> dict:
    from src.models.factory import ModelAdapter
    ycol = f"logvol_{h}" if target == "vol" else f"crash_{h}"
    train_start = pd.Timestamp(get_config()["validation"]["train_start"])
    rows = d[(d.index >= train_start) & d[ycol].notna()]
    info = {"model": model, "target": target, "n_train": int(len(rows)), "train_end": str(rows.index.max().date())}
    if model == "hist_mean":
        return {**info, "value": float(rows[ycol].mean()), "features": [], "adapter": None}
    if model == "persistence":
        return {**info, "bias": float((rows[ycol] - rows["log_rv_20"]).mean()), "features": ["log_rv_20"],
                "adapter": None}
    if model == HAR_LONG:
        c = har_long_cfg()
        rows = d[(d.index >= pd.Timestamp(c["train_start"])) & d[ycol].notna()]
        adapter = ModelAdapter("linear", "reg", c["params"], seed=int(get_config()["project"]["seed"]),
                               n_jobs=int(get_config()["project"].get("model_n_jobs", 4))).fit(rows[c["features"]],
                                                                                              rows[ycol])
        return {"model": model, "target": target, "n_train": int(len(rows)), "train_end": str(rows.index.max().date()),
                "train_start": str(rows.index.min().date()), "params": c["params"], "features": c["features"],
                "adapter": adapter}
    params = risk_tuning()[f"{target}|{model}|{h}"]["params"]
    if model == "har":
        feats, base = acfg()["har_features"], "linear"
    elif model == "logit_vol":
        feats, base = acfg()["crash_logit_features"], "logistic"
    elif model == "xgboost_asia":
        feats, base = _core(d, "core_asia"), "xgboost"
    else:
        feats, base = _core(d), "xgboost"
    task = "reg" if target == "vol" else "clf"
    adapter = ModelAdapter(base, task, params, seed=int(get_config()["project"]["seed"]),
                           n_jobs=int(get_config()["project"].get("model_n_jobs", 4))).fit(rows[feats], rows[ycol])
    return {**info, "params": params, "features": feats, "adapter": adapter}


def _predict_part(part: dict, x: pd.DataFrame) -> float:
    if part["model"] == "hist_mean":
        return float(part["value"])
    if part["model"] == "persistence":
        return float(x["log_rv_20"].iloc[0] + part["bias"])
    return float(part["adapter"].predict(x[part["features"]])[0])


def train_risk_production(data: pd.DataFrame) -> dict[int, tuple[dict, dict]]:
    """Devuelve {h: (artefacto, metadatos)} con los modelos de riesgo seleccionados en validación."""
    summary = read_json(path("reports") / "risk_summary.json")
    if summary is None:
        return {}
    d = add_risk_columns(data)
    long = read_parquet(path("data_processed") / "backtest" / "risk_oos.parquet")
    lo_q, hi_q = acfg()["range_quantiles"]
    train_start = pd.Timestamp(get_config()["validation"]["train_start"])
    out = {}
    for h in horizons():
        hs = summary["horizons"][str(h)]
        vol = _train_part(d, "vol", hs["vol"]["selected"], h)
        har = vol if hs["vol"]["selected"] == "har" else _train_part(d, "vol", "har", h)
        crash = _train_part(d, "crash", hs["crash"]["selected"], h)
        y = d[f"ret_{h}"]
        known = y[(y.index >= train_start) & y.notna()]
        rng = {"method": hs["range"]["selected"], "mu": float(known.mean())}
        if rng["method"] == "vol_scaled":
            har_oos = long[(long["horizon"] == h) & (long["target"] == "vol") & (long["model"] == "har")]
            har_oos = har_oos.set_index("date")
            mu_t = historical_mean_predictions(y, h, start=train_start).reindex(har_oos.index)
            u = (y.reindex(har_oos.index) - mu_t) / (np.exp(har_oos["pred"]) * np.sqrt(h / 252))
            u = u.dropna()
            rng["z"] = [float(np.quantile(u, lo_q)), float(np.quantile(u, hi_q))]
            rng["n_residuals"] = int(len(u))
        else:
            rng["q"] = [float(np.quantile(known, lo_q)), float(np.quantile(known, hi_q))]
        art = {"vol": vol, "har": har, "crash": crash, "range": rng,
               "crash_threshold": float(acfg()["crash_thresholds"][h])}

        def _m(p):
            from src.models.production import _meta_clean
            return _meta_clean(p)

        meta = {"vol": _m(vol), "crash": _m(crash), "range": rng, "crash_threshold": art["crash_threshold"],
                "confidence": {"vol": hs["vol"]["confidence"], "crash": hs["crash"]["confidence"],
                               "range": hs["range"]["confidence"]},
                "test": {"vol_r2_vs_ref": hs["vol"]["test"]["table"][hs["vol"]["selected"]]["r2_vs_ref"],
                         "vol_r2_vs_hist": hs["vol"]["test"]["table"][hs["vol"]["selected"]]["r2_vs_hist"],
                         "crash_auc": hs["crash"]["test"]["table"][hs["crash"]["selected"]]["auc"],
                         "crash_auc_ci": hs["crash"]["test"]["table"][hs["crash"]["selected"]]["auc_ci"],
                         "range_coverage": hs["range"]["test"]["table"][hs["range"]["selected"]]["coverage"]}}
        out[h] = (art, meta)
    return out


def predict_risk(art: dict, data: pd.DataFrame, h: int) -> dict:
    """Riesgo esperado para la última fila de `data`."""
    d = add_risk_columns(data.tail(400))
    x = d.iloc[[-1]]
    vol = float(np.exp(_predict_part(art["vol"], x)))
    sigma_h = float(np.exp(_predict_part(art["har"], x)) * np.sqrt(h / 252))
    rng = art["range"]
    if rng["method"] == "vol_scaled":
        lo, hi = rng["mu"] + sigma_h * rng["z"][0], rng["mu"] + sigma_h * rng["z"][1]
    else:
        lo, hi = rng["q"]
    crash = float(np.clip(_predict_part(art["crash"], x), EPS, 1 - EPS))
    return {"vol_forecast": vol, "typical_move": vol * np.sqrt(h / 252), "return_low": float(lo),
            "return_high": float(hi), "range_method": rng["method"], "crash_prob": crash,
            "crash_threshold": art["crash_threshold"]}
