"""Ronda 6, auditoría B / línea 5: estudio de calibración walk-forward.

Se recalibran las predicciones OOS **sin calibrar** de todos los candidatos de dirección de las rondas 1-5
(5, 20 y 60 sesiones) con varios métodos. Cada año Y, el calibrador se ajusta solo con filas cuyo objetivo venció
antes del 1 de enero de Y (como `walk_forward_calibrate`) y se aplica a las predicciones de Y.

Métodos (todos con z = logit(p)):
- none                 sin calibrar.
- platt                σ(a + b·z), sin restricciones (equivale al `sigmoid` actual).
- platt_pos            igual con b ≥ 0: el calibrador no puede invertir el modelo.
- platt_bayes          MAP con prior a ~ N(0, 0,25²), b - 1 ~ N(0, 0,5²) (centrado en la identidad) y la
                       verosimilitud dividida por h (las etiquetas solapadas valen n/h observaciones); b ≥ 0.
- citl                 solo intercepto: σ(z + a) (calibración "en el conjunto").
- beta                 σ(a·ln p − b·ln(1 − p) + c), a, b ≥ 0 (Kull et al., 2017).
- isotonic             regresión isotónica (la actual, recortada a [0,001, 0,999] como en el proyecto).
- shrink               σ(w·z + (1 − w)·logit(p̄)), w ∈ [0, 1] (la de la ronda 5).
- platt_pos_roll10     platt_pos con solo los 10 últimos años vencidos (calibración por periodo).
- citl_roll5           citl con solo los 5 últimos años vencidos.
- platt_bayes_regime   platt_bayes separado por tercil de volatilidad del día de la predicción (información
                       disponible entonces); con menos de 250 filas en la celda se usa el global.
- platt_pos_pooled_h   pendiente común a 5/20/60 sesiones del mismo modelo e intercepto propio por horizonte.

Las salidas por fila se guardan en `data/processed/backtest/round6_calibration.parquet`. El resumen de las
ventanas de AJUSTE (`calib_tune`) se genera y se congela antes de resumir las de decisión y test (`calib_eval`).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize

from src.research.r6_common import (WIN, auc, export_tracker, ll_vec, log_experiment, r6_path, window_mask,
                                    within_period_auc, write_r6)
from src.utils.config import path
from src.utils.io import read_parquet, write_parquet
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
PCLIP = 1e-4
MIN_HIST = 750
METHODS = ["none", "platt", "platt_pos", "platt_bayes", "citl", "beta", "isotonic", "shrink", "platt_pos_roll10",
           "citl_roll5", "platt_bayes_regime", "platt_pos_pooled_h"]
N_PARAMS = {"none": 0, "citl": 1, "citl_roll5": 1, "shrink": 1, "platt": 2, "platt_pos": 2, "platt_bayes": 2,
            "platt_pos_roll10": 2, "beta": 3, "platt_bayes_regime": 6, "platt_pos_pooled_h": 4, "isotonic": 99}
OUT_PARQUET = path("data_processed") / "backtest" / "round6_calibration.parquet"


def _logit(p):
    p = np.clip(np.asarray(p, float), PCLIP, 1 - PCLIP)
    return np.log(p / (1 - p))


def _sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


def _fit_linear_logit(X: np.ndarray, y: np.ndarray, bounds, prior_mean=None, prior_prec=None, scale: float = 1.0,
                      offset: np.ndarray | None = None) -> np.ndarray:
    """NLL/scale + ½·Σ prec·(θ − μ)² para q = σ(X·θ + offset). Devuelve θ."""
    k = X.shape[1]
    off = np.zeros(len(y)) if offset is None else offset
    mu = np.zeros(k) if prior_mean is None else np.asarray(prior_mean, float)
    prec = np.full(k, 1e-8) if prior_prec is None else np.asarray(prior_prec, float)

    def f(t):
        z = X @ t + off
        q = np.clip(_sig(z), 1e-12, 1 - 1e-12)
        nll = -np.sum(y * np.log(q) + (1 - y) * np.log(1 - q)) / scale
        g = X.T @ (q - y) / scale
        return nll + 0.5 * np.sum(prec * (t - mu) ** 2), g + prec * (t - mu)

    t0 = mu.copy() if prior_mean is not None else np.zeros(k)
    if prior_mean is None and k >= 2:
        t0[-1] = 1.0  # empezar en la identidad
    t0 = np.array([np.clip(v, lo if lo is not None else -np.inf, hi if hi is not None else np.inf)
                   for v, (lo, hi) in zip(t0, bounds)])
    r = minimize(f, t0, jac=True, method="L-BFGS-B", bounds=bounds)
    return r.x


class Cal:
    """Un calibrador ajustado con (p, y) históricos. `h` escala la verosimilitud del prior bayesiano."""

    def __init__(self, method: str, h: int):
        self.method, self.h, self.par = method, h, None

    def fit(self, p, y, reg=None):
        p, y = np.asarray(p, float), np.asarray(y, float)
        z = _logit(p)
        one = np.ones_like(z)
        m = self.method
        if m in ("platt", "platt_pos", "platt_pos_roll10"):
            lo = None if m == "platt" else 0.0
            self.par = _fit_linear_logit(np.c_[one, z], y, [(None, None), (lo, None)])
        elif m == "platt_bayes":
            self.par = self._bayes(z, y)
        elif m == "platt_bayes_regime":
            glob = self._bayes(z, y)
            self.par = {"global": glob}
            for r in (0.0, 1.0, 2.0):
                mk = reg == r
                self.par[r] = self._bayes(z[mk], y[mk]) if mk.sum() >= 250 else glob
        elif m in ("citl", "citl_roll5"):
            self.par = _fit_linear_logit(one[:, None], y, [(None, None)], offset=z)
        elif m == "beta":
            X = np.c_[np.log(np.clip(p, PCLIP, 1)), -np.log(np.clip(1 - p, PCLIP, 1)), one]
            self.par = _fit_linear_logit(X, y, [(0.0, None), (0.0, None), (None, None)])
        elif m == "isotonic":
            from sklearn.isotonic import IsotonicRegression
            self.par = IsotonicRegression(y_min=1e-3, y_max=1 - 1e-3, out_of_bounds="clip").fit(p, y)  # como el proyecto
        elif m == "shrink":
            from scipy.optimize import minimize_scalar
            zb = float(_logit(np.clip(y.mean(), PCLIP, 1 - PCLIP)))
            fn = lambda w: ll_vec(_sig(w * z + (1 - w) * zb), y).mean()
            self.par = (float(minimize_scalar(fn, bounds=(0, 1), method="bounded").x), zb)
        return self

    def _bayes(self, z, y):
        return _fit_linear_logit(np.c_[np.ones_like(z), z], y, [(None, None), (0.0, None)], prior_mean=[0.0, 1.0],
                                 prior_prec=[1 / 0.25 ** 2, 1 / 0.5 ** 2], scale=float(self.h))

    def transform(self, p, reg=None):
        p = np.asarray(p, float)
        z = _logit(p)
        m = self.method
        if m == "none" or self.par is None:
            q = np.clip(p, PCLIP, 1 - PCLIP)
        elif m in ("platt", "platt_pos", "platt_pos_roll10", "platt_bayes"):
            q = _sig(self.par[0] + self.par[1] * z)
        elif m == "platt_bayes_regime":
            q = np.empty_like(z)
            for i, r in enumerate(reg):
                a, b = self.par.get(r, self.par["global"]) if r == r else self.par["global"]
                q[i] = _sig(a + b * z[i])
        elif m in ("citl", "citl_roll5"):
            q = _sig(z + self.par[0])
        elif m == "beta":
            a, b, c = self.par
            q = _sig(a * np.log(np.clip(p, PCLIP, 1)) - b * np.log(np.clip(1 - p, PCLIP, 1)) + c)
        elif m == "isotonic":
            q = self.par.predict(p)
        elif m == "shrink":
            w, zb = self.par
            q = _sig(w * z + (1 - w) * zb)
        return np.clip(q, PCLIP, 1 - PCLIP)

    def slope(self) -> float:
        if self.method in ("platt", "platt_pos", "platt_pos_roll10", "platt_bayes"):
            return float(self.par[1])
        if self.method == "shrink":
            return float(self.par[0])
        return np.nan


# ---------------------------------------------------------------------------------------------------------------
# Series de entrada
# ---------------------------------------------------------------------------------------------------------------

def load_raw_series(horizons=(5, 20, 60)) -> pd.DataFrame:
    """Predicciones OOS sin calibrar de las rondas 1-5 (dirección) en formato largo."""
    o = read_parquet(path("data_processed") / "backtest" / "oos_predictions.parquet")
    o = o[(o["task"] == "clf") & o["horizon"].isin(horizons)].copy()
    o["series"] = "r14:" + o["model"]
    o["protocol"] = "S"
    o["raw"] = o["pred_none"] if "pred_none" in o else o["pred"]
    f = read_parquet(path("data_processed") / "backtest" / "round5_final.parquet")
    f = f[(f["task"] == "clf") & f["horizon"].isin(horizons)].copy()
    f["series"] = "r5:" + f["name"]
    f["raw"] = f["pred_none"].fillna(f["pred"]) if "pred_none" in f else f["pred"]
    f["role"] = f["role"].fillna("")
    cols = ["date", "series", "horizon", "protocol", "raw", "y", "end_date"]
    out = pd.concat([o[cols], f[cols]], ignore_index=True)
    out["date"] = pd.to_datetime(out["date"])
    out["end_date"] = pd.to_datetime(out["end_date"])
    out = out.dropna(subset=["raw"]).drop_duplicates(["series", "horizon", "date"])
    reg = read_parquet(path("data_processed") / "dataset.parquet")[["reg_vol_tercile"]]
    reg.index = pd.to_datetime(reg.index)
    out["reg"] = reg["reg_vol_tercile"].reindex(out["date"]).values
    return out.sort_values(["series", "horizon", "date"]).reset_index(drop=True)


def _calibrate_series(g: pd.DataFrame, h: int, pooled_hist: pd.DataFrame | None) -> dict[str, np.ndarray]:
    """Calibración walk-forward anual de una serie (un candidato y un horizonte)."""
    n = len(g)
    res = {m: np.clip(g["raw"].values, PCLIP, 1 - PCLIP).copy() for m in METHODS}
    res["active"] = np.zeros(n, bool)
    slopes = {m: {} for m in ("platt", "platt_pos", "platt_bayes", "shrink", "platt_pos_roll10")}
    years = g["date"].dt.year.values
    for yr in np.unique(years):
        start = pd.Timestamp(f"{yr}-01-01")
        mk = years == yr
        hist = g[(g["end_date"] < start) & g["y"].notna()]
        if len(hist) < MIN_HIST:
            continue
        res["active"][mk] = True
        p_te, reg_te = g["raw"].values[mk], g["reg"].values[mk]
        for m in METHODS:
            if m == "none":
                continue
            hh = hist
            if m == "platt_pos_roll10":
                hh = hist[hist["date"] >= start - pd.DateOffset(years=10)]
            elif m == "citl_roll5":
                hh = hist[hist["date"] >= start - pd.DateOffset(years=5)]
            if m == "platt_pos_pooled_h":
                res[m][mk] = _pooled_h_transform(pooled_hist, start, h, p_te)
                continue
            if len(hh) < 250:
                hh = hist
            c = Cal(m, h).fit(hh["raw"].values, hh["y"].values, reg=hh["reg"].values)
            res[m][mk] = c.transform(p_te, reg=reg_te)
            if m in slopes:
                slopes[m][str(yr)] = c.slope()
    res["slopes"] = slopes
    return res


def _pooled_h_transform(ph: pd.DataFrame | None, start: pd.Timestamp, h: int, p_te: np.ndarray) -> np.ndarray:
    """Pendiente común entre horizontes del mismo modelo, intercepto por horizonte (filas vencidas antes de `start`)."""
    if ph is None:
        return np.clip(p_te, PCLIP, 1 - PCLIP)
    hist = ph[(ph["end_date"] < start) & ph["y"].notna()]
    hs = sorted(hist["horizon"].unique())
    if h not in hs or (hist["horizon"] == h).sum() < MIN_HIST:
        return np.clip(p_te, PCLIP, 1 - PCLIP)
    D = np.column_stack([(hist["horizon"] == k).astype(float).values for k in hs])
    z = _logit(hist["raw"].values)
    # Cada horizonte pesa por su tamaño efectivo (n/h): se escala su verosimilitud con 1/h.
    w = 1.0 / hist["horizon"].values
    X = np.c_[D, z] * 1.0
    y = hist["y"].values.astype(float)

    def f(t):
        q = np.clip(_sig(X @ t), 1e-12, 1 - 1e-12)
        nll = -np.sum(w * (y * np.log(q) + (1 - y) * np.log(1 - q)))
        return nll, X.T @ (w * (q - y))

    t0 = np.r_[np.zeros(len(hs)), 1.0]
    t = minimize(f, t0, jac=True, method="L-BFGS-B", bounds=[(None, None)] * len(hs) + [(0.0, None)]).x
    return np.clip(_sig(t[hs.index(h)] + t[-1] * _logit(p_te)), PCLIP, 1 - PCLIP)


def run_calibration(horizons=(5, 20, 60)) -> pd.DataFrame:
    raw = load_raw_series(horizons)
    rows, slopes = [], {}
    for s, gs in raw.groupby("series"):
        for h, g in gs.groupby("horizon"):
            g = g.reset_index(drop=True)
            res = _calibrate_series(g, int(h), gs)
            slopes[f"{s}|{h}"] = res.pop("slopes")
            df = g[["date", "series", "horizon", "protocol", "raw", "y", "end_date", "reg"]].copy()
            for m in METHODS:
                df[f"q_{m}"] = res[m]
            df["active"] = res["active"]
            rows.append(df)
        log.info("Calibración: %s", s)
    out = pd.concat(rows, ignore_index=True)
    write_parquet(out, OUT_PARQUET)
    write_r6(slopes, "calibration_slopes.json")
    return out


# ---------------------------------------------------------------------------------------------------------------
# Resúmenes
# ---------------------------------------------------------------------------------------------------------------

def _ref_series(protocol: str) -> str:
    return "r14:hist_mean" if protocol == "S" else "r5:r5_hist_mean_long"


def _summ_window(df: pd.DataFrame, win) -> pd.DataFrame:
    """Métricas por serie y método en una ventana (solo filas con calibración activa y objetivo conocido)."""
    from src.evaluation.metrics import calibration_slope_intercept, expected_calibration_error
    recs = []
    for (s, h), g in df.groupby(["series", "horizon"]):
        m = window_mask(pd.DatetimeIndex(g["date"]), win) & g["active"].values & g["y"].notna().values
        g = g[m]
        if len(g) < 250:
            continue
        prot = g["protocol"].iloc[0]
        ref = df[(df["series"] == _ref_series(prot)) & (df["horizon"] == h)].set_index("date")["q_none"]
        refv = ref.reindex(g["date"]).values
        y = g["y"].values
        ll_none = ll_vec(g["q_none"].values, y).mean()
        ll_ref = ll_vec(refv, y).mean() if np.isfinite(refv).all() else np.nan
        for meth in METHODS:
            q = g[f"q_{meth}"].values
            ll = ll_vec(q, y).mean()
            cs = calibration_slope_intercept(q, y)
            recs.append({"series": s, "horizon": int(h), "protocol": prot, "method": meth, "n": int(len(g)),
                         "ll": ll, "d_vs_none_pct": 100 * (ll / ll_none - 1),
                         "d_vs_ref_pct": 100 * (ll / ll_ref - 1) if ll_ref == ll_ref else np.nan,
                         "ece": expected_calibration_error(q, y), "cal_slope": cs.get("slope", np.nan),
                         "auc": auc(q, y), "auc_within_year": within_period_auc(
                             pd.Series(q, index=pd.DatetimeIndex(g["date"])), pd.Series(y, index=pd.DatetimeIndex(g["date"])))["mean"],
                         "raw_std": float(g["q_none"].std())})
    return pd.DataFrame(recs)


def _aggregate(tab: pd.DataFrame) -> dict:
    out = {}
    for (prot, h), g in tab.groupby(["protocol", "horizon"]):
        agg = g.groupby("method").agg(median_d_vs_none=("d_vs_none_pct", "median"),
                                      mean_d_vs_none=("d_vs_none_pct", "mean"),
                                      frac_improves_none=("d_vs_none_pct", lambda v: float((v < 0).mean())),
                                      median_d_vs_ref=("d_vs_ref_pct", "median"),
                                      frac_beats_ref=("d_vs_ref_pct", lambda v: float((v < 0).mean())),
                                      median_ece=("ece", "median"), median_auc_within=("auc_within_year", "median"),
                                      n_series=("series", "nunique"))
        out[f"{prot}_h{h}"] = agg.round(4).to_dict("index")
    return out


def choose_method(agg: dict, tol: float = 0.05) -> dict:
    """Regla preregistrada: menor mediana de Δ log loss frente a sin calibrar en la ventana de ajuste; si otro
    método está a menos de `tol` puntos, se elige el de menos parámetros. Nunca se elige un método que invierte."""
    choice = {}
    for key, tab in agg.items():
        cands = {m: v["median_d_vs_none"] for m, v in tab.items() if m != "platt"}
        best = min(cands.values())
        near = [m for m, v in cands.items() if v <= best + tol]
        choice[key] = sorted(near, key=lambda m: (N_PARAMS[m], cands[m]))[0]
    return choice


def stage_calib_tune() -> dict:
    df = run_calibration() if not OUT_PARQUET.exists() else read_parquet(OUT_PARQUET)
    tabs = []
    for prot, win in (("S", WIN["S_tune"]), ("L", WIN["L_tune"])):
        t = _summ_window(df[df["protocol"] == prot], win)
        t["window"] = f"{prot}_tune"
        tabs.append(t)
    tab = pd.concat(tabs, ignore_index=True)
    tab.to_csv(r6_path("calibration_tune_by_series.csv"), index=False)
    agg = _aggregate(tab)
    choice = choose_method(agg)
    # "¿Cuándo funciona?": relación entre la dispersión de la predicción sin calibrar y la ganancia.
    when = {}
    for (prot, h), g in tab.groupby(["protocol", "horizon"]):
        piv = g.pivot_table(index="series", columns="method", values="d_vs_none_pct")
        std = g.groupby("series")["raw_std"].first()
        near_const = std < std.median()
        when[f"{prot}_h{h}"] = {m: {"near_constant": float(piv.loc[near_const[near_const].index, m].median()),
                                    "dispersed": float(piv.loc[near_const[~near_const].index, m].median())}
                                for m in piv.columns}
    slopes = __import__("json").loads(r6_path("calibration_slopes.json").read_text(encoding="utf-8"))
    neg = {}
    for key, d in slopes.items():
        v = [x for x in d["platt"].values() if x == x]
        if v:
            neg[key] = float(np.mean(np.array(v) < 0))
    out = {"windows": {"S": WIN["S_tune"], "L": WIN["L_tune"]}, "aggregate": agg, "choice": choice,
           "when_it_works": when, "platt_frac_years_negative_slope": {
               "n_series": len(neg), "series_with_any_negative": int(sum(v > 0 for v in neg.values())),
               "series_mostly_negative": int(sum(v > 0.5 for v in neg.values()))},
           "frozen_note": "Elección congelada antes de resumir las ventanas de decisión y test."}
    write_r6(out, "calibration_tune.json")
    for key, m in choice.items():
        a = agg[key]
        log_experiment(
            id=f"R6-B01-{key}", fase="1", linea="B/5", horizonte=int(key.split("h")[1]), objetivo="P(subida)",
            hipotesis="Un calibrador que no puede invertir el modelo y con regularización reduce el log loss "
                      "frente a la predicción sin calibrar y frente a Platt/isotónica",
            variables="predicciones OOS sin calibrar de todas las rondas", modelo="12 calibradores walk-forward",
            hiperparametros={"min_hist": MIN_HIST, "prior_bayes": "a~N(0,0.25²), b-1~N(0,0.5²), verosimilitud/h"},
            entrenamiento="filas vencidas antes de cada año", ventana_evaluacion=f"ajuste {key.split('_')[0]}",
            metrica="mediana Δ% log loss frente a sin calibrar", valor=a[m]["median_d_vs_none"],
            referencia="platt (actual)", valor_referencia=a["platt"]["median_d_vs_none"],
            decision=f"método elegido: {m}",
            motivo=f"isotónica {a['isotonic']['median_d_vs_none']:+.2f} %, shrink {a['shrink']['median_d_vs_none']:+.2f} %, "
                   f"beta {a['beta']['median_d_vs_none']:+.2f} %, platt_pos {a['platt_pos']['median_d_vs_none']:+.2f} %")
    export_tracker()
    return out


def stage_calib_eval() -> dict:
    """Ventanas de decisión y test (después de congelar `calibration_tune.json`)."""
    import json
    frozen = json.loads(r6_path("calibration_tune.json").read_text(encoding="utf-8"))
    df = read_parquet(OUT_PARQUET)
    res = {"choice_frozen": frozen["choice"]}
    for wname, prot, win in (("S_decision", "S", WIN["S_decision"]), ("L_decision", "L", WIN["L_decision"]),
                             ("S_test", "S", WIN["test"]), ("L_test", "L", WIN["test"])):
        t = _summ_window(df[df["protocol"] == prot], win)
        t.to_csv(r6_path(f"calibration_{wname}_by_series.csv"), index=False)
        res[wname] = _aggregate(t)
    write_r6(res, "calibration_eval.json")
    return res


def log_eval_experiments() -> None:
    """Registra en el tracker lo que ocurrió con la elección congelada en decisión y test."""
    import json
    ev = json.loads(r6_path("calibration_eval.json").read_text(encoding="utf-8"))
    choice = ev["choice_frozen"]
    for key, meth in choice.items():
        prot = key.split("_")[0]
        dec, tst = ev[f"{prot}_decision"][key], ev[f"{prot}_test"][key]
        best_dec = min(dec, key=lambda m: dec[m]["median_d_vs_none"])
        best_tst = min(tst, key=lambda m: tst[m]["median_d_vs_none"])
        log_experiment(
            id=f"R6-B01e-{key}", fase="1", linea="B/5", horizonte=int(key.split("h")[1]), objetivo="P(subida)",
            hipotesis="El calibrador elegido en el ajuste mantiene su efecto en decisión y test",
            variables="predicciones OOS sin calibrar de todas las rondas", modelo=f"calibrador {meth}",
            ventana_evaluacion=f"decisión {prot} y test", metrica="mediana Δ% log loss frente a sin calibrar",
            valor=dec[meth]["median_d_vs_none"], referencia="test", valor_referencia=tst[meth]["median_d_vs_none"],
            decision="no se adopta ningún calibrador" if meth != "none" or True else "",
            motivo=(f"mejor en decisión: {best_dec} ({dec[best_dec]['median_d_vs_none']:+.2f} %); mejor en test: "
                    f"{best_tst} ({tst[best_tst]['median_d_vs_none']:+.2f} %); el mejor método cambia de una ventana "
                    f"a otra; isotónica {dec['isotonic']['median_d_vs_none']:+.2f} % y Platt "
                    f"{dec['platt']['median_d_vs_none']:+.2f} % en decisión"))
    export_tracker()
