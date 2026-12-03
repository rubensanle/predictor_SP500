"""Ronda 9 (60 sesiones): rango del 80 %, caída fuerte y P(subida) estructural con el protocolo L y la volatilidad
prevista de `har_long` (ronda 8, en producción).

Reglas en `docs/ROUND9_PREREGISTRATION.md`. Solo investigación: nada de producción importa este módulo.

En cada pliegue se ajusta el HAR de `har_long` (Ridge sobre log rv_5, rv_20, rv_60 y rv_250, α = 100, desde 1955) con
las filas de entrenamiento. σ̂ = exp(log σ̂)·√(60/252) usa sus valores ajustados en el entrenamiento y su predicción
en la prueba (que coincide con el backtest de producción).

- Línea 1 (H9-1): rango del 80 % de `ret_60`: regresión cuantílica sobre σ̂ (`qr_all`, `qr_roll20`) o μ + σ̂·z con los
  residuos estandarizados del pliegue (`scaled_all`). Referencia: cuantiles incondicionales expansivos desde 1955.
- Línea 2 (H9-2): logística de `crash_60` (< −10 %) sobre log σ̂. Referencia: frecuencia histórica desde 1955.
- Línea 3 (H9-3): P(subida) = 1 − F̂(−μ/σ̂), F̂ la distribución empírica de (R − μ)/σ̂ en el pliegue, con μ la deriva
  histórica (`drift`) o el tipo a 3 meses más la prima media (`rf`). Referencia: frecuencia de subidas del pliegue.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.research import r8
from src.research.r6_common import WIN, dm_test, holm, ll_vec, window_mask
from src.utils.config import get_model_config, path
from src.utils.io import read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
R9_DIR = path("reports") / "experiments" / "round9"
EVAL_PARQUET = path("data_processed") / "backtest" / "round9_eval.parquet"
TUNE_PARQUET = path("data_processed") / "backtest" / "round9_tune.parquet"

H, P = 60, "L"
TAU = (0.10, 0.90)
COVER, COVER_TOL = 0.80, 0.05
RANGE_VARIANTS = ("qr_all", "qr_roll20", "scaled_all")
UP_VARIANTS = ("drift", "rf")
ROLL20 = 5040
RF_START = pd.Timestamp("1960-01-01")
CRASH_C = 1.0
L_START = "1955-01-01"
# Candidatos evaluados antes en la misma salida a 60 sesiones (Bonferroni informativo, preregistro §5).
N_PREVIOUS = {"range60": 2, "crash60": 3, "clf60": 59}
DECADES = (("1990", "1999"), ("2000", "2009"), ("2010", "2020"), ("2021", "2026"))


def r9_path(name: str):
    R9_DIR.mkdir(parents=True, exist_ok=True)
    return R9_DIR / name


def load_data() -> pd.DataFrame:
    d = r8.load_data()
    d["y3m_ff"] = d["y3m"].ffill()  # solo para la predicción de la variante `rf` si falta el dato del día
    return d


# ---------------------------------------------------------------------------------------------------------------
# σ̂ del pliegue (HAR de `har_long`)
# ---------------------------------------------------------------------------------------------------------------

def fold_sigma(d: pd.DataFrame, tr: np.ndarray, te: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    from src.models.factory import ModelAdapter
    c = get_model_config()["block_a"]["har_long"]
    feats = c["features"]
    ad = ModelAdapter("linear", "reg", c["params"], seed=r8._seed()).fit(d.iloc[tr][feats], d.iloc[tr][f"logvol_{H}"])
    k = np.sqrt(H / 252)
    return np.exp(ad.predict(d.iloc[tr][feats])) * k, np.exp(ad.predict(d.iloc[te][feats])) * k


def fold_cache(d: pd.DataFrame, phase: str) -> list[dict]:
    """Pliegues del protocolo L con el purgado de las rondas 6-8 y el σ̂ del pliegue."""
    out = []
    for fold in r8._folds(d, P, phase):
        tr, te = r8._split(d, fold, H, P, f"logvol_{H}")
        if len(tr) < r8._min_train() or len(te) == 0:
            continue
        s_tr, s_te = fold_sigma(d, tr, te)
        out.append({"label": fold.label, "tr": tr, "te": te, "s_tr": s_tr, "s_te": s_te})
    return out


def _target_rows(d: pd.DataFrame, f: dict, col: str, start: pd.Timestamp | None = None):
    y = d[col].to_numpy(float)
    m = ~np.isnan(y[f["tr"]])
    if start is not None:
        m &= (d.index[f["tr"]] >= start)
    return f["tr"][m], f["s_tr"][m], m


# ---------------------------------------------------------------------------------------------------------------
# Línea 1: rango del 80 %
# ---------------------------------------------------------------------------------------------------------------

def fit_qr(x: np.ndarray, y: np.ndarray, tau: float) -> tuple[float, float]:
    from sklearn.linear_model import QuantileRegressor
    m = QuantileRegressor(quantile=tau, alpha=0.0, solver="highs").fit(np.asarray(x).reshape(-1, 1), y)
    return float(m.intercept_), float(m.coef_[0])


def range_fold(variant: str, r_tr: np.ndarray, s_tr: np.ndarray, s_te: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict]:
    if variant == "scaled_all":
        mu = float(r_tr.mean())
        z = np.quantile((r_tr - mu) / s_tr, TAU)
        lo, hi = mu + s_te * z[0], mu + s_te * z[1]
        info = {"mu": mu, "z_lo": float(z[0]), "z_hi": float(z[1])}
    else:
        if variant == "qr_roll20":
            r_tr, s_tr = r_tr[-ROLL20:], s_tr[-ROLL20:]
        (a0, b0), (a1, b1) = fit_qr(s_tr, r_tr, TAU[0]), fit_qr(s_tr, r_tr, TAU[1])
        lo, hi = a0 + b0 * s_te, a1 + b1 * s_te
        info = {"a_lo": a0, "b_lo": b0, "a_hi": a1, "b_hi": b1}
    return np.minimum(lo, hi), np.maximum(lo, hi), info


def run_range(d: pd.DataFrame, folds: list[dict], variant: str) -> pd.DataFrame:
    col = f"ret_{H}"
    rows = []
    for f in folds:
        tr, s_tr, _ = _target_rows(d, f, col)
        lo, hi, info = range_fold(variant, d[col].to_numpy(float)[tr], s_tr, f["s_te"])
        rows.append(pd.DataFrame({"lo": lo, "hi": hi, "sigma": f["s_te"], "fold": f["label"],
                                  "params": json.dumps(info)}, index=d.index[f["te"]]))
    return r8._frame(d, rows, col, H)


def uncond_L(d: pd.DataFrame) -> pd.DataFrame:
    """Cuantiles incondicionales expansivos desde 1955 con objetivos vencidos (la referencia de H8-1b)."""
    y = d[f"ret_{H}"]
    known = y.where(d.index >= pd.Timestamp(L_START)).shift(H)
    return pd.DataFrame({"lo": known.expanding(min_periods=250).quantile(TAU[0]),
                         "hi": known.expanding(min_periods=250).quantile(TAU[1])})


def pinball_vec(y, lo, hi) -> np.ndarray:
    from src.models.risk import pinball
    y, lo, hi = (np.asarray(v, float) for v in (y, lo, hi))
    return pinball(y, lo, TAU[0]) + pinball(y, hi, TAU[1])


def coverage(y, lo, hi) -> dict:
    y, lo, hi = (np.asarray(v, float) for v in (y, lo, hi))
    return {"coverage": float(np.mean((y >= lo) & (y <= hi))), "below": float(np.mean(y < lo)),
            "above": float(np.mean(y > hi)), "mean_width": float(np.mean(hi - lo))}


def _cover_ok(c: float) -> bool:
    return bool(abs(c - COVER) <= COVER_TOL + 1e-12)


def tune_range(d: pd.DataFrame, folds: list[dict], store: list) -> dict:
    ref = uncond_L(d)
    res, dfs = {}, {}
    for v in RANGE_VARIANTS:
        df = run_range(d, folds, v)
        rr = ref.reindex(df.index)
        m = window_mask(df.index, "L_tune") & df["y"].notna().values & rr["lo"].notna().values
        df = df[m]
        pc = pinball_vec(df["y"], df["lo"], df["hi"])
        pr = pinball_vec(df["y"], rr.loc[df.index, "lo"], rr.loc[df.index, "hi"])
        res[v] = {"n": int(len(df)), "pinball": float(pc.mean()), "ref_pinball": float(pr.mean()),
                  "pct_vs_reference": float(100 * (pc.mean() / pr.mean() - 1)),
                  **coverage(df["y"], df["lo"], df["hi"])}
        res[v]["coverage_ok"] = _cover_ok(res[v]["coverage"])
        dfs[v] = df
        st = df[["lo", "hi", "y"]].copy()
        st["line"], st["name"] = "range60", f"r9_range|{v}"
        store.append(st.reset_index())
    ok = [v for v in RANGE_VARIANTS if res[v]["coverage_ok"]]
    chosen = min(ok, key=lambda v: res[v]["pinball"]) if ok else None
    out = {"variants": res, "chosen": chosen,
           "passes_filter": bool(chosen is not None and res[chosen]["pinball"] < res[chosen]["ref_pinball"])}
    log.info("ajuste range60: elegido %s, filtro %s", chosen, out["passes_filter"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Línea 2: caída fuerte
# ---------------------------------------------------------------------------------------------------------------

def run_crash(d: pd.DataFrame, folds: list[dict]) -> pd.DataFrame:
    from src.models.factory import ModelAdapter
    col = f"crash_{H}"
    y = d[col].to_numpy(float)
    rows = []
    for f in folds:
        tr, s_tr, _ = _target_rows(d, f, col)
        xtr = pd.DataFrame({"log_sigma": np.log(s_tr)})
        xte = pd.DataFrame({"log_sigma": np.log(f["s_te"])})
        ad = ModelAdapter("logistic", "clf", {"C": CRASH_C}, seed=r8._seed()).fit(xtr, y[tr])
        lr = ad.model.named_steps["model"]
        rows.append(pd.DataFrame({"pred": ad.predict(xte), "base": float(y[tr].mean()), "fold": f["label"],
                                  "coef": float(lr.coef_[0][0])}, index=d.index[f["te"]]))
    return r8._frame(d, rows, col, H)


def crash_hist_L(d: pd.DataFrame) -> pd.Series:
    from src.baselines.baselines import historical_mean_predictions
    return historical_mean_predictions(d[f"crash_{H}"], H, start=L_START)


def _crash_refs(d: pd.DataFrame, df: pd.DataFrame, idx) -> dict[str, np.ndarray]:
    """Referencias de la línea 2: frecuencia histórica desde 1955, diaria (`hist_mean_L`) y del pliegue. Se usa la
    mejor de las dos (interpretación estricta del preregistro)."""
    return {"hist_mean_L": crash_hist_L(d).reindex(idx).values, "hist(in-fold)": df.loc[idx, "base"].values}


def tune_crash(d: pd.DataFrame, folds: list[dict], store: list) -> dict:
    df = run_crash(d, folds)
    df = df[window_mask(df.index, "L_tune") & df["y"].notna().values]
    y = df["y"].values
    lc = ll_vec(df["pred"].values, y)
    refs = {k: ll_vec(v, y) for k, v in _crash_refs(d, df, df.index).items()}
    best = min(refs, key=lambda k: refs[k].mean())
    st = df[["pred", "base", "y"]].copy()
    st["line"], st["name"] = "crash60", "r9_crash_sig"
    store.append(st.reset_index())
    out = {"n": int(len(df)), "events": int(y.sum()), "loss": float(lc.mean()),
           "reference_losses": {k: float(v.mean()) for k, v in refs.items()}, "reference": best,
           "pct_vs_reference": float(100 * (lc.mean() / refs[best].mean() - 1)),
           "coef_by_fold": {str(k): float(g["coef"].iloc[0]) for k, g in df.groupby("fold")},
           "passes_filter": bool(lc.mean() < refs[best].mean())}
    log.info("ajuste crash60: Δ frente a %s %.2f %%, filtro %s", best, out["pct_vs_reference"], out["passes_filter"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Línea 3: P(subida) estructural
# ---------------------------------------------------------------------------------------------------------------

def structural_prob(u: np.ndarray, thr: np.ndarray) -> np.ndarray:
    """P(u > thr) con la distribución empírica de u (estricto: un retorno exactamente 0 no cuenta como subida)."""
    us = np.sort(np.asarray(u, float))
    return 1.0 - np.searchsorted(us, np.asarray(thr, float), side="right") / len(us)


def up_fold(variant: str, r_tr, s_tr, s_te, rf_tr=None, rf_te=None) -> tuple[np.ndarray, dict]:
    k = H / 252
    if variant == "drift":
        mu = float(np.mean(r_tr))
        mu_tr, mu_te = np.full(len(r_tr), mu), np.full(len(s_te), mu)
        info = {"mu": mu}
    else:
        erp = float(np.mean(r_tr - rf_tr / 100 * k))
        mu_tr, mu_te = rf_tr / 100 * k + erp, rf_te / 100 * k + erp
        info = {"erp": erp}
    u = (r_tr - mu_tr) / s_tr
    return structural_prob(u, -mu_te / s_te), info


def run_up(d: pd.DataFrame, folds: list[dict], variant: str) -> pd.DataFrame:
    col = f"up_{H}"
    up, ret = d[col].to_numpy(float), d[f"ret_{H}"].to_numpy(float)
    rf, rf_ff = d["y3m"].to_numpy(float), d["y3m_ff"].to_numpy(float)
    rows = []
    for f in folds:
        tr_all, _, _ = _target_rows(d, f, col)
        base = float(up[tr_all].mean())  # frecuencia del pliegue desde 1955 (referencia directa)
        if variant == "drift":
            tr, s_tr, _ = _target_rows(d, f, f"ret_{H}")
            p, info = up_fold(variant, ret[tr], s_tr, f["s_te"])
        else:
            tr, s_tr, m = _target_rows(d, f, f"ret_{H}", RF_START)
            ok = ~np.isnan(rf[tr])
            tr, s_tr = tr[ok], s_tr[ok]
            p, info = up_fold(variant, ret[tr], s_tr, f["s_te"], rf[tr], rf_ff[f["te"]])
        rows.append(pd.DataFrame({"pred": p, "base": base, "fold": f["label"], "params": json.dumps(info)},
                                 index=d.index[f["te"]]))
    return r8._frame(d, rows, col, H)


def tune_up(d: pd.DataFrame, folds: list[dict], store: list) -> dict:
    res = {}
    for v in UP_VARIANTS:
        df = run_up(d, folds, v)
        df = df[window_mask(df.index, "L_tune") & df["y"].notna().values]
        lc, lb = ll_vec(df["pred"].values, df["y"].values), ll_vec(df["base"].values, df["y"].values)
        t = dm_test(lc, lb, H)
        res[v] = {"n": int(len(df)), "loss": float(lc.mean()), "base_loss": float(lb.mean()),
                  "pct_vs_base": t["pct"], "dm_p_vs_base": t["p"],
                  "pred_range": [float(df["pred"].min()), float(df["pred"].max())]}
        st = df[["pred", "base", "y"]].copy()
        st["line"], st["name"] = "clf60", f"r9_up|{v}"
        store.append(st.reset_index())
    chosen = min(res, key=lambda v: res[v]["loss"])
    out = {"variants": res, "chosen": chosen, "passes_filter": bool(res[chosen]["loss"] < res[chosen]["base_loss"])}
    log.info("ajuste clf60: elegido %s, Δ frente al pliegue %.2f %%, filtro %s", chosen, res[chosen]["pct_vs_base"],
             out["passes_filter"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Ajuste y congelación
# ---------------------------------------------------------------------------------------------------------------

def stage_tune(d: pd.DataFrame | None = None) -> dict:
    d = load_data() if d is None else d
    folds = fold_cache(d, "tune")
    store = []
    out = {"generated_at_utc": utc_now_str(), "range60": tune_range(d, folds, store),
           "crash60": tune_crash(d, folds, store), "clf60": tune_up(d, folds, store)}
    write_parquet(pd.concat(store, ignore_index=True), TUNE_PARQUET)
    write_json(out, r9_path("tune_results.json"))
    fin = {"frozen_at_utc": utc_now_str(), "range60": {}, "crash60": {}, "clf60": {}}
    if out["range60"]["passes_filter"]:
        fin["range60"]["r9_range_L"] = {"protocol": P, "variant": out["range60"]["chosen"]}
    if out["crash60"]["passes_filter"]:
        fin["crash60"]["r9_crash_sig"] = {"protocol": P, "C": CRASH_C}
    if out["clf60"]["passes_filter"]:
        fin["clf60"]["r9_up_L"] = {"protocol": P, "variant": out["clf60"]["chosen"]}
    fin["sha256"] = r8._sha({k: v for k, v in fin.items() if k != "sha256"})
    write_json(fin, r9_path("finalists.json"))
    log.info("Finalistas congelados: %s", fin["sha256"])
    return out


def load_frozen() -> dict:
    fin = json.loads(r9_path("finalists.json").read_text(encoding="utf-8"))
    sha = fin.pop("sha256")
    if r8._sha(fin) != sha:
        raise RuntimeError("finalists.json de la ronda 9 ha cambiado desde que se congeló")
    fin["sha256"] = sha
    return fin


# ---------------------------------------------------------------------------------------------------------------
# Decisión (regla de la ronda 6, §6, adaptada; ROUND9_PREREGISTRATION.md §5)
# ---------------------------------------------------------------------------------------------------------------

def _production_crash() -> pd.Series:
    r = read_parquet(path("data_processed") / "backtest" / "risk_oos.parquet")
    r["date"] = pd.to_datetime(r["date"])
    return r[(r["horizon"] == H) & (r["target"] == "crash") & (r["model"] == "hist_mean")].set_index("date")["pred"]


def _auc(p, y) -> float:
    from sklearn.metrics import roc_auc_score
    y = np.asarray(y, float)
    return float(roc_auc_score(y, p)) if len(np.unique(y)) == 2 else float("nan")


def decide_range(d: pd.DataFrame, folds: list[dict], F: dict, store: list) -> tuple[dict, dict]:
    from src.research.r6_decide import _mde_pct
    ref = uncond_L(d)
    prod = r8._production_risk("range").rename(columns={"q_lo": "lo", "q_hi": "hi"})[["lo", "hi"]].dropna()
    rows, dfs = {}, {}
    for name, spec in F.items():
        df = run_range(d, folds, spec["variant"])
        dfs[name] = df
        rr = ref.reindex(df.index)
        m = window_mask(df.index, "L_decision") & df["y"].notna().values & rr["lo"].notna().values
        idx = df.index[m]
        y = df.loc[idx, "y"].values
        pc = pinball_vec(y, df.loc[idx, "lo"], df.loc[idx, "hi"])
        pr = pinball_vec(y, rr.loc[idx, "lo"], rr.loc[idx, "hi"])
        t = dm_test(pc, pr, H)
        win = {}
        for wname in ("S_decision", "test"):
            mw = window_mask(df.index, wname) & df["y"].notna().values
            iw = df.index[mw].intersection(prod.index)
            yw = df.loc[iw, "y"].values
            win[wname] = {"n": int(len(iw)),
                          "pinball": float(pinball_vec(yw, df.loc[iw, "lo"], df.loc[iw, "hi"]).mean()),
                          "production_pinball": float(pinball_vec(yw, prod.loc[iw, "lo"], prod.loc[iw, "hi"]).mean()),
                          **coverage(yw, df.loc[iw, "lo"], df.loc[iw, "hi"]),
                          "production_coverage": coverage(yw, prod.loc[iw, "lo"], prod.loc[iw, "hi"])["coverage"]}
            win[wname]["pct_vs_production"] = float(100 * (win[wname]["pinball"] / win[wname]["production_pinball"] - 1))
        cov_dec = coverage(y, df.loc[idx, "lo"], df.loc[idx, "hi"])
        r = {"protocol": P, **spec, "decision_window": WIN["L_decision"], "n": int(len(idx)), "n_eff": int(len(idx) // H),
             "loss": float(pc.mean()), "best_baseline": "uncond_L", "best_baseline_loss": float(pr.mean()),
             "pct_vs_best_baseline": t["pct"], "dm_p": t["p"], "mde_pct": _mde_pct(pc - pr, float(pr.mean()), H),
             "decision_coverage": cov_dec, "reference_decision_coverage": coverage(y, rr.loc[idx, "lo"], rr.loc[idx, "hi"]),
             "loss_2010_2020": win["S_decision"]["pinball"],
             "production_loss_2010_2020": win["S_decision"]["production_pinball"], "vs_production_2010_2020": win["S_decision"],
             "test": win["test"]}
        r["cond5"] = _cover_ok(cov_dec["coverage"])
        rows[name] = r
        st = df[["lo", "hi", "y"]].copy()
        st["line"], st["name"] = "range60", name
        store.append(st.reset_index())
    if not rows:
        return {"finalists": {}, "adopted": None, "note": "ningún candidato pasó el filtro"}, dfs
    ph = holm({n: r["dm_p"] for n, r in rows.items()})
    m_global = N_PREVIOUS["range60"] + len(rows)
    for n, r in rows.items():
        r["dm_p_holm"] = ph[n]
        r["dm_p_bonferroni_global"] = float(min(1.0, r["dm_p"] * m_global))
        r["cond1"] = bool(r["loss"] < r["best_baseline_loss"])
        r["cond2"] = bool(r["dm_p_holm"] < 0.10)
        r["cond3"] = bool(r["loss_2010_2020"] <= r["production_loss_2010_2020"])
    elig = [n for n, r in rows.items() if r["cond1"] and r["cond2"] and r["cond3"] and r["cond5"]]
    veto, adopted = None, None
    if elig:
        cand = min(elig, key=lambda n: rows[n]["loss"])
        tw = rows[cand]["test"]
        veto = {"candidate": cand, "test_pinball": tw["pinball"], "production_test_pinball": tw["production_pinball"],
                "test_coverage": tw["coverage"], "pinball_ok": bool(tw["pinball"] < tw["production_pinball"]),
                "coverage_ok": _cover_ok(tw["coverage"])}
        veto["passes"] = bool(veto["pinball_ok"] and veto["coverage_ok"])
        adopted = cand if veto["passes"] else None
    log.info("range60: elegibles %s · veto %s · adoptado %s", elig, veto, adopted)
    return {"finalists": rows, "eligible_1_3_5": elig, "test_veto": veto, "adopted": adopted, "m_global": m_global}, dfs


def _clf_decide(d: pd.DataFrame, df: pd.DataFrame, refs_fn, prod: pd.Series, spec: dict, line: str) -> dict:
    from src.research.r6_decide import _cal_slope, _mde_pct
    m = window_mask(df.index, "L_decision") & df["y"].notna().values
    idx = df.index[m]
    y = df.loc[idx, "y"].values
    lc = ll_vec(df.loc[idx, "pred"].values, y)
    bl = {k: ll_vec(v, y) for k, v in refs_fn(idx).items() if np.isfinite(v).all()}
    best = min(bl, key=lambda k: bl[k].mean())
    t = dm_test(lc, bl[best], H)
    own = ll_vec(df.loc[idx, "base"].values, y)
    t_own = dm_test(lc, own, H)
    l3c, l3p, n3 = r8._vs_production_2010_2020(df, prod, ll_vec)
    mt = window_mask(df.index, "test") & df["y"].notna().values
    it = df.index[mt]
    yt = df.loc[it, "y"].values
    t_test_own = dm_test(ll_vec(df.loc[it, "pred"].values, yt), ll_vec(df.loc[it, "base"].values, yt), H)
    r = {"protocol": P, **spec, "decision_window": WIN["L_decision"], "n": int(len(idx)), "n_eff": int(len(idx) // H),
         "loss": float(lc.mean()), "best_baseline": best, "best_baseline_loss": float(bl[best].mean()),
         "baseline_losses": {k: float(x.mean()) for k, x in bl.items()}, "pct_vs_best_baseline": t["pct"],
         "dm_p": t["p"], "pct_vs_direct_reference": t_own["pct"], "dm_p_vs_direct_reference": t_own["p"],
         "mde_pct": _mde_pct(lc - bl[best], float(bl[best].mean()), H),
         "loss_2010_2020": l3c, "production_loss_2010_2020": l3p, "n_2010_2020": n3,
         "test_pct_vs_direct_reference": t_test_own["pct"], "test_dm_p_vs_direct_reference": t_test_own["p"],
         "cal_slope_decision": float(_cal_slope(df.loc[idx, "pred"].values, y)),
         "ece_decision": r8._ece(df.loc[idx, "pred"].values, y), "reference_ece_decision": r8._ece(df.loc[idx, "base"].values, y),
         "auc_decision": _auc(df.loc[idx, "pred"].values, y), "auc_test": _auc(df.loc[it, "pred"].values, yt),
         "ece_test": r8._ece(df.loc[it, "pred"].values, yt), "events_decision": int(y.sum()),
         "pred_range_decision": [float(df.loc[idx, "pred"].min()), float(df.loc[idx, "pred"].max())],
         "mean_abs_shift_vs_reference_pts": float(100 * np.mean(np.abs(df.loc[idx, "pred"].values - df.loc[idx, "base"].values)))}
    r["cond5"] = bool(r["cal_slope_decision"] > 0)
    if "coef" in df:
        r["coef_by_fold"] = {str(k): float(g["coef"].iloc[0]) for k, g in df.groupby("fold")}
    return r


def decide_crash(d: pd.DataFrame, folds: list[dict], F: dict, store: list) -> tuple[dict, dict]:
    prod = _production_crash()
    rows, dfs = {}, {}
    for name, spec in F.items():
        df = run_crash(d, folds)
        dfs[name] = df
        rows[name] = _clf_decide(d, df, lambda idx, df=df: _crash_refs(d, df, idx), prod, spec, "crash60")
        st = df[["pred", "base", "y"]].copy()
        st["line"], st["name"] = "crash60", name
        store.append(st.reset_index())
    return r8._finish(rows, dfs, prod, ll_vec, N_PREVIOUS["crash60"], "crash60"), dfs


def decide_up(d: pd.DataFrame, folds: list[dict], F: dict, store: list) -> tuple[dict, dict]:
    from src.research.r6_phase import _ext_baselines
    prod = r8._production_clf(H)
    ext = _ext_baselines(H, P, "clf")
    rows, dfs = {}, {}
    for name, spec in F.items():
        df = run_up(d, folds, spec["variant"])
        dfs[name] = df

        def refs(idx, df=df):
            out = {"zero": np.full(len(idx), 0.5), "hist(in-fold)": df.loc[idx, "base"].values}
            out.update({bn: s.reindex(idx).values for bn, s in ext.items()})
            return out

        rows[name] = _clf_decide(d, df, refs, prod, spec, "clf60")
        st = df[["pred", "base", "y"]].copy()
        st["line"], st["name"] = "clf60", name
        store.append(st.reset_index())
    return r8._finish(rows, dfs, prod, ll_vec, N_PREVIOUS["clf60"], "clf60"), dfs


def stage_decide(d: pd.DataFrame | None = None) -> dict:
    d = load_data() if d is None else d
    fin = load_frozen()
    folds = fold_cache(d, "eval")
    store = []
    out = {"generated_at_utc": utc_now_str(), "sha256_finalists": fin["sha256"]}
    out["range60"], _ = decide_range(d, folds, fin["range60"], store)
    out["crash60"], _ = decide_crash(d, folds, fin["crash60"], store)
    out["clf60"], _ = decide_up(d, folds, fin["clf60"], store)
    if store:
        write_parquet(pd.concat(store, ignore_index=True), EVAL_PARQUET)
    write_json(out, r9_path("decision.json"))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Comprobaciones post hoc (no deciden nada)
# ---------------------------------------------------------------------------------------------------------------

def stage_posthoc(d: pd.DataFrame | None = None) -> dict:
    """Resultados por década de cada finalista frente a su referencia y a producción; en el rango, cobertura por cola."""
    d = load_data() if d is None else d
    e = read_parquet(EVAL_PARQUET)
    e["date"] = pd.to_datetime(e["date"])
    out = {"generated_at_utc": utc_now_str()}
    ref_r = uncond_L(d)
    prod_r = r8._production_risk("range").rename(columns={"q_lo": "lo", "q_hi": "hi"})[["lo", "hi"]]
    prod_c, prod_u = _production_crash(), r8._production_clf(H)
    for (line, name), g in e[e["y"].notna()].groupby(["line", "name"]):
        g = g.set_index("date")
        res = {}
        for a, b in DECADES:
            w = g.loc[a:b]
            if w.empty:
                continue
            row = {"n": int(len(w))}
            if line == "range60":
                rr = ref_r.reindex(w.index)
                lc = pinball_vec(w["y"], w["lo"], w["hi"])
                t = dm_test(lc, pinball_vec(w["y"], rr["lo"], rr["hi"]), H)
                row.update({"pct_vs_uncond_L": t["pct"], "dm_p_vs_uncond_L": t["p"],
                            **coverage(w["y"], w["lo"], w["hi"]),
                            "uncond_L_coverage": coverage(w["y"], rr["lo"], rr["hi"])["coverage"]})
                pp = prod_r.reindex(w.index)
                if pp.notna().all().all():
                    t = dm_test(lc, pinball_vec(w["y"], pp["lo"], pp["hi"]), H)
                    row.update({"pct_vs_production": t["pct"], "dm_p_vs_production": t["p"],
                                "production_coverage": coverage(w["y"], pp["lo"], pp["hi"])["coverage"]})
            else:
                lc = ll_vec(w["pred"].values, w["y"].values)
                t = dm_test(lc, ll_vec(w["base"].values, w["y"].values), H)
                row.update({"pct_vs_fold_frequency": t["pct"], "dm_p_vs_fold_frequency": t["p"],
                            "auc": _auc(w["pred"].values, w["y"].values), "freq": float(w["y"].mean()),
                            "mean_pred": float(w["pred"].mean())})
                pv = (prod_c if line == "crash60" else prod_u).reindex(w.index)
                if pv.notna().all():
                    t = dm_test(lc, ll_vec(pv.values, w["y"].values), H)
                    row.update({"pct_vs_production": t["pct"], "dm_p_vs_production": t["p"]})
            res[f"{a}-{b}"] = row
        out[f"{line}|{name}"] = res
    write_json(out, r9_path("posthoc.json"))
    log.info("Post hoc guardado: %d series", len(out) - 1)
    return out
