"""Experimento LAB-1: ¿una variable nueva mejora la predicción de producción? (entorno aislado).

Diseño (fijado en `configs/config.yaml` → `lab` ANTES de ver resultados; la especificación se congela con SHA-256):
- No se reentrena el modelo de producción. Se evalúa una capa de aumento sobre sus predicciones fuera de muestra:
      clf:  logit(p') = a + b_prod · logit(p) + b_feat · z        reg:  r' = a + b_prod · r + b_feat · z
  con z la variable estandarizada con la media y desviación del entrenamiento de cada pliegue.
- Walk-forward anual: para cada año se ajusta con las predicciones OOS anteriores cuyo objetivo ya había vencido
  (purga: fin del objetivo < primera sesión del año), con al menos `min_train_sessions` sesiones; los coeficientes
  se contraen hacia «sin cambio» (a=0, b_prod=1, b_feat=0) conservando `shrinkage_retain` (fijo, no se ajusta).
- Regla de decisión, SOLO con validación 2010-2020: mejora de la pérdida (log loss / MSE) con Diebold-Mariano
  HAC unilateral ajustado por Holm < `max_holm_p` sobre todas las comparaciones del experimento; mejora en al
  menos `min_share_years_improved` de los años; mejora en las dos mitades; la ECE no empeora más de
  `max_ece_increase` salvo que se deba a infraconfianza (pendiente de calibración ≥ 1, efecto esperado de la
  contracción fija); cobertura de la variable ≥ `min_validation_coverage`.
- El test (2021-hoy) se informa pero no decide nada.
El experimento solo escribe su resultado; nunca toca models/ ni la producción. Adoptar exige aprobación explícita.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd
from scipy import stats

from src.evaluation.compare import holm_adjusted, windows
from src.evaluation.metrics import calibration_slope_intercept, expected_calibration_error
from src.evaluation.stats_tests import diebold_mariano
from src.utils.config import get_config, horizons, path
from src.utils.io import read_json, read_parquet

RULE_VERSION = "LAB-1"
EPS = 1e-6


class ExperimentError(ValueError):
    pass


def rule() -> dict:
    lab = get_config().get("lab", {})
    keys = ("rule_version", "max_holm_p", "min_share_years_improved", "require_both_halves", "max_ece_increase",
            "shrinkage_retain", "min_train_sessions", "min_validation_coverage", "max_staleness_sessions")
    return {k: lab.get(k) for k in keys}


def freeze(spec: dict) -> tuple[dict, str]:
    """Especificación congelada (con la regla vigente) y su huella SHA-256."""
    full = {**spec, "rule": rule()}
    blob = json.dumps(full, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    return full, hashlib.sha256(blob).hexdigest()


def _logit(p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return np.log(p / (1 - p))


def production_oos(h: int, oos: pd.DataFrame | None = None) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Predicciones OOS (2000-hoy) del candidato de producción: dirección y rentabilidad esperada."""
    sel = read_json(path("reports") / "metrics_summary.json", {}).get("selection", {}).get(str(h), {})
    if not sel:
        raise ExperimentError("No hay selección de producción para ese horizonte")
    if oos is None:
        p = path("data_processed") / "backtest" / "oos_predictions.parquet"
        if not p.exists():
            raise ExperimentError("El laboratorio solo funciona en local: falta la tabla OOS del backtest")
        oos = read_parquet(p)
    model, cal = (sel["clf_candidate"].split("+") + ["none"])[:2]
    w = oos[oos["horizon"] == h]
    c = w[(w["task"] == "clf") & (w["model"] == model)]
    col = f"pred_{cal}" if f"pred_{cal}" in c.columns and c[f"pred_{cal}"].notna().any() else "pred"
    clf = pd.DataFrame({"date": pd.to_datetime(c["date"]), "end": pd.to_datetime(c["end_date"]),
                        "pred": c[col].astype(float), "y": c["y"].astype(float)}).dropna().sort_values("date")
    r = w[(w["task"] == "reg") & (w["model"] == sel["reg_model"])]
    reg = pd.DataFrame({"date": pd.to_datetime(r["date"]), "end": pd.to_datetime(r["end_date"]),
                        "pred": r["pred"].astype(float), "y": r["y"].astype(float)}).dropna().sort_values("date")
    return clf.reset_index(drop=True), reg.reset_index(drop=True), sel


def _fit(target: str, base: np.ndarray, z: np.ndarray, y: np.ndarray, retain: float) -> dict:
    if target == "clf":
        from sklearn.linear_model import LogisticRegression
        X = np.column_stack([_logit(base), z])
        m = LogisticRegression(C=1e6, max_iter=1000).fit(X, y.astype(int))
        a, bp, bf = float(m.intercept_[0]), float(m.coef_[0, 0]), float(m.coef_[0, 1])
    else:
        X = np.column_stack([np.ones_like(base), base, z])
        a, bp, bf = (float(v) for v in np.linalg.lstsq(X, y, rcond=None)[0])
    return {"a": retain * a, "b_prod": 1 + retain * (bp - 1), "b_feat": retain * bf}


def _apply(target: str, coef: dict, base: np.ndarray, z: np.ndarray) -> np.ndarray:
    if target == "clf":
        return 1 / (1 + np.exp(-(coef["a"] + coef["b_prod"] * _logit(base) + coef["b_feat"] * z)))
    return coef["a"] + coef["b_prod"] * base + coef["b_feat"] * z


def _loss(target: str, pred: np.ndarray, y: np.ndarray) -> np.ndarray:
    if target == "clf":
        p = np.clip(pred, EPS, 1 - EPS)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return (y - pred) ** 2


def walk_forward(frame: pd.DataFrame, feature: pd.Series, target: str, h: int, cfg: dict) -> pd.DataFrame:
    """Predicciones aumentadas año a año sin mirar al futuro. Sin dato de la variable se usa la de producción."""
    df = frame.copy()
    df["x"] = feature.reindex(df["date"]).to_numpy()
    df["aug"] = np.nan
    df["fold_coef"] = None
    retain = float(cfg.get("shrinkage_retain", 0.5))
    min_train = int(cfg.get("min_train_sessions", 1000))
    vs, _ = windows()["validation"]
    for yr in sorted(df.loc[df["date"] >= vs, "date"].dt.year.unique()):
        start = pd.Timestamp(f"{yr}-01-01")
        test = df["date"].dt.year == yr
        tr = df[(df["end"] < start) & df["x"].notna()]
        if len(tr) < min_train:
            continue
        mu, sd = float(tr["x"].mean()), float(tr["x"].std())
        if not np.isfinite(sd) or sd <= 0:
            continue
        coef = _fit(target, tr["pred"].to_numpy(), ((tr["x"] - mu) / sd).clip(-5, 5).to_numpy(),
                    tr["y"].to_numpy(), retain)
        te = df[test]
        z = ((te["x"] - mu) / sd).clip(-5, 5).to_numpy()
        aug = _apply(target, coef, te["pred"].to_numpy(), np.nan_to_num(z))
        aug = np.where(np.isnan(te["x"].to_numpy()), te["pred"].to_numpy(), aug)
        df.loc[test, "aug"] = aug
    return df


def _one_sided_p(dm: dict) -> float:
    """p unilateral de «el aumento tiene menor pérdida» a partir del DM bilateral."""
    stat, n = dm.get("dm_stat"), dm.get("n", 0)
    if stat is None or not np.isfinite(stat) or n < 30:
        return 1.0
    return float(stats.t.cdf(stat, df=n - 1))   # stat < 0 => aumento mejor


def evaluate(df: pd.DataFrame, target: str, h: int, cfg: dict) -> dict:
    vs, ve = windows()["validation"]
    ts, _ = windows()["test"]
    out = {}
    for name, m in (("validation", (df["date"] >= vs) & (df["date"] <= ve)), ("test", df["date"] >= ts)):
        w = df[m & df["aug"].notna()]
        if w.empty:
            out[name] = {"n": 0}
            continue
        y = w["y"].to_numpy()
        lp, la = _loss(target, w["pred"].to_numpy(), y), _loss(target, w["aug"].to_numpy(), y)
        dm = diebold_mariano(la, lp, h)
        years = {}
        for yr, g in w.groupby(w["date"].dt.year):
            yy = g["y"].to_numpy()
            years[int(yr)] = float(np.mean(_loss(target, g["aug"].to_numpy(), yy) -
                                           _loss(target, g["pred"].to_numpy(), yy)))
        res = {"n": int(len(w)), "loss_prod": float(lp.mean()), "loss_aug": float(la.mean()),
               "improvement_pct": float(100 * (lp.mean() - la.mean()) / lp.mean()),
               "dm_stat": dm.get("dm_stat"), "p_one_sided": _one_sided_p(dm), "by_year_diff": years,
               "share_years_improved": float(np.mean([v < 0 for v in years.values()])) if years else 0.0,
               "coverage": float(m[m].index.isin(w.index[w["x"].notna()]).mean()) if m.any() else 0.0}
        if target == "clf":
            res["ece_prod"] = expected_calibration_error(w["pred"].to_numpy(), y)
            res["ece_aug"] = expected_calibration_error(w["aug"].to_numpy(), y)
            res["calibration_slope_aug"] = calibration_slope_intercept(w["aug"].to_numpy(), y)["slope"]
        if name == "validation":
            mid = pd.Timestamp(f"{(vs.year + ve.year) // 2 + 1}-01-01")
            halves = []
            for hm in (w["date"] < mid, w["date"] >= mid):
                g = w[hm]
                halves.append(float(np.mean(_loss(target, g["aug"].to_numpy(), g["y"].to_numpy()) -
                                            _loss(target, g["pred"].to_numpy(), g["y"].to_numpy()))) if len(g) else 0.0)
            res["halves_diff"] = halves
        out[name] = res
    return out


def run_lab1(spec: dict, oos: pd.DataFrame | None = None, feature: pd.Series | None = None) -> dict:
    """Ejecuta el experimento. `spec`: {"variable": {...}, "horizons": [...], "targets": ["clf","reg"]}."""
    from src.lab.variables import load_variable
    cfg = rule()
    hs = [int(h) for h in spec.get("horizons") or horizons()]
    targets = [t for t in spec.get("targets") or ["clf", "reg"] if t in ("clf", "reg")]
    if not hs or not targets:
        raise ExperimentError("Indica al menos un horizonte y un objetivo (clf o reg)")
    if feature is None:
        feature, info = load_variable(spec["variable"])
    else:
        info = {"method": "inyectada", "notes": [], "spec": spec.get("variable", {})}
    feature = feature.copy()
    feature.index = pd.to_datetime(feature.index)
    results, pvals = {}, {}
    for h in hs:
        clf, reg, sel = production_oos(h, oos)
        for t in targets:
            frame = clf if t == "clf" else reg
            wf = walk_forward(frame, feature, t, h, cfg)
            ev = evaluate(wf, t, h, cfg)
            key = f"h{h}_{t}"
            results[key] = {"horizon": h, "target": t,
                            "production_candidate": sel["clf_candidate"] if t == "clf" else sel["reg_model"], **ev}
            pvals[key] = ev.get("validation", {}).get("p_one_sided", 1.0)
    holm = holm_adjusted(pvals)
    for key, r in results.items():
        v = r.get("validation", {})
        checks = {
            "mejora_significativa": v.get("n", 0) > 0 and v["loss_aug"] < v["loss_prod"] and
                                     holm[key] < float(cfg["max_holm_p"]),
            "estable_por_años": v.get("share_years_improved", 0) >= float(cfg["min_share_years_improved"]),
            "ambas_mitades": (not cfg.get("require_both_halves")) or all(d < 0 for d in v.get("halves_diff", [1])),
            "cobertura": v.get("coverage", 0) >= float(cfg["min_validation_coverage"]),
        }
        if r["target"] == "clf":
            # La contracción fija vuelve prudentes (menos extremas) las probabilidades de una variable informativa y
            # eso sube la ECE sin ser un riesgo: solo bloquea el empeoramiento por SOBRECONFIANZA (pendiente < 1).
            slope = v.get("calibration_slope_aug")
            checks["calibracion"] = v.get("n", 0) > 0 and (
                v["ece_aug"] - v["ece_prod"] <= float(cfg["max_ece_increase"])
                or (slope is not None and np.isfinite(slope) and slope >= 1.0))
        r["p_holm"] = holm[key]
        r["checks"] = checks
        r["passes_rule"] = bool(all(checks.values()))
    return {"rule_version": RULE_VERSION, "rule": cfg, "variable": info["spec"], "variable_method": info["method"],
            "variable_notes": info["notes"], "results": results,
            "summary": {k: r["passes_rule"] for k, r in results.items()},
            "note": "El test (2021-hoy) se muestra solo como información: no interviene en la decisión."}


def final_coefficients(h: int, target: str, feature: pd.Series, oos: pd.DataFrame | None = None) -> dict:
    """Coeficientes para producción, ajustados con todas las predicciones OOS ya vencidas (misma contracción)."""
    cfg = rule()
    clf, reg, _ = production_oos(h, oos)
    frame = (clf if target == "clf" else reg).copy()
    frame["x"] = feature.reindex(frame["date"]).to_numpy()
    tr = frame.dropna(subset=["x"])
    if len(tr) < int(cfg.get("min_train_sessions", 1000)):
        raise ExperimentError("Datos insuficientes para el ajuste final")
    mu, sd = float(tr["x"].mean()), float(tr["x"].std())
    coef = _fit(target, tr["pred"].to_numpy(), ((tr["x"] - mu) / sd).clip(-5, 5).to_numpy(), tr["y"].to_numpy(),
                float(cfg.get("shrinkage_retain", 0.5)))
    return {"coef": coef, "feature_mean": mu, "feature_std": sd, "n_train": int(len(tr)),
            "train_period": [str(tr["date"].min().date()), str(tr["date"].max().date())]}
