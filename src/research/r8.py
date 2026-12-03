"""Ronda 8 (20 y 60 sesiones): volatilidad a 60 con el protocolo L, frecuencia base a 60 y *nowcast* a 20.

Reglas en `docs/ROUND8_PREREGISTRATION.md`. Solo investigación: nada de producción importa este módulo.

- Línea 1 (H8-1): log-volatilidad a 60 sesiones con un HAR de volatilidad realizada (Ridge sobre log rv_5, rv_20,
  rv_60 y opcionalmente rv_250), protocolo L (entrena desde 1955, ajusta en 1975-1989, decide en 1990-2020).
  H8-1b (rango del 80 % escalado con esa volatilidad) solo se evalúa si H8-1 se adopta.
- Línea 2 (H8-2): frecuencia base de subidas a 60 sesiones con ventana móvil o ponderada, protocolos S y L.
- Línea 3 (H8-3): logit P = logit(logística de producción a 20 sesiones) + θ·z, con z la señal `orth` de la ronda 7,
  protocolo S.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from src.models import blocke
from src.research import r6_models as M
from src.research.r6_common import WIN, dm_test, holm, ll_vec, window_mask
from src.utils.config import get_config, get_model_config, path
from src.utils.io import read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger
from src.validation.splits import train_test_indices

log = get_logger(__name__)
R8_DIR = path("reports") / "experiments" / "round8"
EVAL_PARQUET = path("data_processed") / "backtest" / "round8_eval.parquet"
TUNE_PARQUET = path("data_processed") / "backtest" / "round8_tune.parquet"

H_VOL, H_BASE, H_NOW = 60, 60, 20
VOL_VARIANTS = {"rv3": ["log_rv_5", "log_rv_20", "log_rv_60"],
                "rv4": ["log_rv_5", "log_rv_20", "log_rv_60", "log_rv_250"]}
BASE_VARIANTS = {"roll10": ("roll", 2520), "roll20": ("roll", 5040), "ewm5": ("ewm", 1260), "ewm10": ("ewm", 2520)}
# Candidatos evaluados antes en la misma salida y horizonte (para el Bonferroni informativo):
# volatilidad a 60: har, xgboost y xgboost_asia del bloque A; dirección: los de la ronda 7 más sus finalistas.
N_PREVIOUS = {"vol60": 3, "clf60": 57 + 1, "clf20": 56 + 1}
NOW_VARIANT = "orth"  # elegida en el ajuste S de la ronda 7 a 20 sesiones (no se vuelve a elegir)


def r8_path(name: str):
    R8_DIR.mkdir(parents=True, exist_ok=True)
    return R8_DIR / name


def load_data() -> pd.DataFrame:
    """Dataset de producción (mismas variables que la logística de producción) + objetivos de riesgo."""
    from src.models.experiments import load_dataset
    from src.models.risk import add_risk_columns
    d = add_risk_columns(load_dataset())
    d["log_rv_250"] = np.log(d["rv_250"].clip(lower=float(get_model_config()["block_a"]["vol_floor"])))
    d["logret_1"] = np.log(d["close"]).diff()
    return d


def _min_train() -> int:
    return int(get_config()["validation"]["min_train_sessions"])


def _seed() -> int:
    return int(get_config()["project"]["seed"])


def _folds(d: pd.DataFrame, P: str, phase: str):
    if phase == "all":
        return M.folds(d, P, "tune") + M.folds(d, P, "eval")
    return M.folds(d, P, phase)


def _split(d: pd.DataFrame, fold, h: int, P: str, ycol: str) -> tuple[np.ndarray, np.ndarray]:
    tr, te = train_test_indices(d.index, fold, h, M.emb(), blocke.prot(P)["train_start"])
    tr = tr[d[ycol].iloc[tr].notna().values]
    return tr, te


def _frame(d: pd.DataFrame, rows: list[pd.DataFrame], ycol: str, h: int) -> pd.DataFrame:
    res = pd.concat(rows)
    res["y"] = d[ycol].reindex(res.index)
    res["end_date"] = d[f"end_date_{h}"].reindex(res.index)
    res.index.name = "date"
    return res


def _sq(pred, y) -> np.ndarray:
    return (np.asarray(y, float) - np.asarray(pred, float)) ** 2


# ---------------------------------------------------------------------------------------------------------------
# Línea 1: volatilidad a 60 sesiones (protocolo L)
# ---------------------------------------------------------------------------------------------------------------

def run_har(d: pd.DataFrame, phase: str, variant: str, alpha: float) -> pd.DataFrame:
    from src.models.factory import ModelAdapter
    ycol, feats, rows = f"logvol_{H_VOL}", VOL_VARIANTS[variant], []
    for fold in _folds(d, "L", phase):
        tr, te = _split(d, fold, H_VOL, "L", ycol)
        if len(tr) < _min_train() or len(te) == 0:
            continue
        ad = ModelAdapter("linear", "reg", {"alpha": alpha}, seed=_seed()).fit(d.iloc[tr][feats], d.iloc[tr][ycol])
        rows.append(pd.DataFrame({"pred": ad.predict(d.iloc[te][feats]), "fold": fold.label}, index=d.index[te]))
    return _frame(d, rows, ycol, H_VOL)


def vol_baselines(d: pd.DataFrame) -> dict[str, pd.Series]:
    """Referencias del protocolo L, como las de producción (`risk._candidate_run`) pero desde 1955."""
    from src.baselines.baselines import historical_mean_predictions
    start = blocke.prot("L")["train_start"]
    y = d[f"logvol_{H_VOL}"]
    gap = (y - d["log_rv_20"]).where(d.index >= pd.Timestamp(start))
    bias = gap.shift(H_VOL).expanding(min_periods=250).mean()
    return {"hist_mean_L": historical_mean_predictions(y, H_VOL, start=start), "persistence_L": d["log_rv_20"] + bias}


def _production_risk(target: str) -> pd.DataFrame:
    r = read_parquet(path("data_processed") / "backtest" / "risk_oos.parquet")
    r["date"] = pd.to_datetime(r["date"])
    model = "hist_mean" if target == "vol" else "uncond"
    return r[(r["horizon"] == H_VOL) & (r["target"] == target) & (r["model"] == model)].set_index("date")


def tune_vol(d: pd.DataFrame, store: list) -> dict:
    alphas = list(get_model_config()["block_a"]["har_grid"]["alpha"])
    trials = {}
    for v in VOL_VARIANTS:
        for a in alphas:
            df = run_har(d, "tune", v, a)
            df = df[df["y"].notna() & window_mask(df.index, "L_tune")]
            trials[(v, a)] = df
    losses = {f"{v}|{a}": float(_sq(df["pred"], df["y"]).mean()) for (v, a), df in trials.items()}
    (v, a) = min(trials, key=lambda k: losses[f"{k[0]}|{k[1]}"])
    df = trials[(v, a)]
    base = vol_baselines(d)
    bl = {n: float(_sq(s.reindex(df.index), df["y"]).mean()) for n, s in base.items()}
    ref = min(bl, key=bl.get)
    st = df[["pred", "y"]].copy()
    st["line"], st["name"] = "vol60", "r8_har_rv_L"
    store.append(st.reset_index())
    out = {"chosen": {"variant": v, "alpha": a}, "losses": losses, "n": int(len(df)), "loss": losses[f"{v}|{a}"],
           "baseline_losses": bl, "reference": ref, "pct_vs_reference": float(100 * (losses[f"{v}|{a}"] / bl[ref] - 1)),
           "passes_filter": bool(losses[f"{v}|{a}"] < bl[ref])}
    log.info("ajuste vol60 L: %s α=%s, Δ frente a %s %.2f %%, filtro %s", v, a, ref, out["pct_vs_reference"],
             out["passes_filter"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Línea 2: frecuencia base a 60 sesiones (S y L)
# ---------------------------------------------------------------------------------------------------------------

def base_rate(y: np.ndarray, pos: np.ndarray, variant: str) -> float:
    """Frecuencia de subidas con ventana móvil (n últimas sesiones) o ponderación exponencial (vida media n)."""
    kind, n = BASE_VARIANTS[variant]
    if kind == "roll":
        return float(np.mean(y[-n:]))
    w = 0.5 ** ((pos.max() - pos) / n)
    return float(np.sum(w * y) / np.sum(w))


def run_base(d: pd.DataFrame, P: str, phase: str, variant: str) -> pd.DataFrame:
    ycol, rows = f"up_{H_BASE}", []
    yall = d[ycol].to_numpy(dtype=float)
    for fold in _folds(d, P, phase):
        tr, te = _split(d, fold, H_BASE, P, ycol)
        if len(tr) < 500 or len(te) == 0:
            continue
        rows.append(pd.DataFrame({"pred": base_rate(yall[tr], tr, variant), "base": float(np.mean(yall[tr])),
                                  "fold": fold.label}, index=d.index[te]))
    return _frame(d, rows, ycol, H_BASE)


def tune_base(d: pd.DataFrame, store: list) -> dict:
    out = {}
    for P in ("S", "L"):
        res = {}
        for v in BASE_VARIANTS:
            df = run_base(d, P, "tune", v)
            df = df[df["y"].notna() & window_mask(df.index, f"{P}_tune")]
            lc, lb = ll_vec(df["pred"], df["y"]).mean(), ll_vec(df["base"], df["y"]).mean()
            res[v] = {"n": int(len(df)), "loss": float(lc), "base_loss": float(lb),
                      "pct_vs_base": float(100 * (lc / lb - 1))}
            st = df[["pred", "base", "y"]].copy()
            st["line"], st["name"] = "clf60", f"r8_base_{P}|{v}"
            store.append(st.reset_index())
        best = min(res, key=lambda k: res[k]["loss"])
        out[P] = {"variants": res, "chosen": best, "passes_filter": bool(res[best]["loss"] < res[best]["base_loss"])}
        log.info("ajuste base60 %s: %s, Δ frente a la expansiva %.2f %%, filtro %s", P, best,
                 res[best]["pct_vs_base"], out[P]["passes_filter"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Línea 3: nowcast asiático sobre la logística de producción a 20 sesiones (S)
# ---------------------------------------------------------------------------------------------------------------

def run_now20(d: pd.DataFrame, phase: str) -> pd.DataFrame:
    from src.models.experiments import best_params, chosen_feature_set, feature_set
    from src.models.factory import ModelAdapter
    from src.research.r7_nowcast import VARIANTS, _logit, _sigmoid, fit_offset_logit, signal
    ycol = f"up_{H_NOW}"
    params = best_params("clf", "logistic", H_NOW)
    feats = feature_set(d, chosen_feature_set("clf", "logistic", H_NOW))
    yall = d[ycol].to_numpy(dtype=float)
    orth, vol = VARIANTS[NOW_VARIANT]
    n_jobs = int(get_config()["project"].get("model_n_jobs", 4))
    rows = []
    for fold in _folds(d, "S", phase):
        tr, te = _split(d, fold, H_NOW, "S", ycol)
        if len(tr) < _min_train() or len(te) == 0:
            continue
        ad = ModelAdapter("logistic", "clf", params, seed=_seed(), n_jobs=n_jobs)
        ad.fit(d.iloc[tr][feats], d.iloc[tr][ycol])
        ptr, pte = ad.predict(d.iloc[tr][feats]), ad.predict(d.iloc[te][feats])
        ztr, zte, info = signal(d, tr, te, orth, vol)
        th = fit_offset_logit(_logit(ptr), ztr, yall[tr])
        rows.append(pd.DataFrame({"pred": _sigmoid(_logit(pte) + th * zte), "base": pte, "z": zte, "coef": th,
                                  "fold": fold.label}, index=d.index[te]))
    return _frame(d, rows, ycol, H_NOW)


def tune_now(d: pd.DataFrame, store: list) -> dict:
    df = run_now20(d, "tune")
    df = df[df["y"].notna() & window_mask(df.index, "S_tune")]
    lc, lb = ll_vec(df["pred"], df["y"]), ll_vec(df["base"], df["y"])
    t = dm_test(lc, lb, H_NOW)
    st = df[["pred", "base", "y"]].copy()
    st["line"], st["name"] = "clf20", "r8_now20_S"
    store.append(st.reset_index())
    out = {"variant": NOW_VARIANT, "n": int(len(df)), "loss": float(lc.mean()), "base_loss": float(lb.mean()),
           "pct_vs_logistic": t["pct"], "dm_p_vs_logistic": t["p"],
           "coef_by_fold": {str(k): float(g["coef"].iloc[0]) for k, g in df.groupby("fold")},
           "passes_filter": bool(lc.mean() < lb.mean())}
    log.info("ajuste now20 S: Δ frente a la logística %.2f %%, filtro %s", t["pct"], out["passes_filter"])
    return out


# ---------------------------------------------------------------------------------------------------------------
# Ajuste y congelación
# ---------------------------------------------------------------------------------------------------------------

def _sha(obj: dict) -> str:
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def stage_tune(d: pd.DataFrame | None = None) -> dict:
    d = load_data() if d is None else d
    store = []
    out = {"generated_at_utc": utc_now_str(), "vol60": tune_vol(d, store), "base60": tune_base(d, store),
           "now20": tune_now(d, store)}
    write_parquet(pd.concat(store, ignore_index=True), TUNE_PARQUET)
    write_json(out, r8_path("tune_results.json"))
    fin = {"frozen_at_utc": utc_now_str(), "vol60": {}, "base60": {}, "now20": {}}
    if out["vol60"]["passes_filter"]:
        fin["vol60"]["r8_har_rv_L"] = {"protocol": "L", **out["vol60"]["chosen"]}
    for P, r in out["base60"].items():
        if r["passes_filter"]:
            fin["base60"][f"r8_base_{P}"] = {"protocol": P, "variant": r["chosen"]}
    if out["now20"]["passes_filter"]:
        fin["now20"]["r8_now20_S"] = {"protocol": "S", "variant": NOW_VARIANT}
    fin["sha256"] = _sha({k: v for k, v in fin.items() if k != "sha256"})
    write_json(fin, r8_path("finalists.json"))
    log.info("Finalistas congelados: %s", fin["sha256"])
    return out


def load_frozen() -> dict:
    fin = json.loads(r8_path("finalists.json").read_text(encoding="utf-8"))
    sha = fin.pop("sha256")
    if _sha(fin) != sha:
        raise RuntimeError("finalists.json de la ronda 8 ha cambiado desde que se congeló")
    fin["sha256"] = sha
    return fin


# ---------------------------------------------------------------------------------------------------------------
# Decisión (regla de la ronda 6, §6, adaptada; ROUND8_PREREGISTRATION.md §5)
# ---------------------------------------------------------------------------------------------------------------

def _production_clf(h: int) -> pd.Series:
    from src.research.r7_nowcast import _production
    return _production(h, "clf")


def _mz_slope(pred, y) -> float:
    return float(np.polyfit(np.asarray(pred, float), np.asarray(y, float), 1)[0])


def _ece(p, y) -> float:
    from src.evaluation.metrics import classification_metrics
    return float(classification_metrics(np.asarray(p, float), np.asarray(y, float))["ece"])


def _test_veto(df: pd.DataFrame, prod: pd.Series, lossf) -> dict:
    mt = window_mask(df.index, "test") & df["y"].notna().values
    it = df.index[mt]
    pv = prod.reindex(it).values
    ok = np.isfinite(pv)
    lt = lossf(df.loc[it, "pred"].values[ok], df.loc[it, "y"].values[ok]).mean()
    lp = lossf(pv[ok], df.loc[it, "y"].values[ok]).mean()
    return {"n": int(ok.sum()), "test_loss": float(lt), "production_test_loss": float(lp),
            "pct": float(100 * (lt / lp - 1)), "passes": bool(lt < lp)}


def _vs_production_2010_2020(df: pd.DataFrame, prod: pd.Series, lossf) -> tuple[float, float, int]:
    m3 = window_mask(df.index, "S_decision") & df["y"].notna().values
    i3 = df.index[m3]
    pv = prod.reindex(i3).values
    ok = np.isfinite(pv)
    return (float(lossf(df.loc[i3, "pred"].values[ok], df.loc[i3, "y"].values[ok]).mean()),
            float(lossf(pv[ok], df.loc[i3, "y"].values[ok]).mean()), int(ok.sum()))


def _finish(rows: dict, dfs: dict, prod: pd.Series, lossf, n_prev: int, key: str) -> dict:
    """Holm entre finalistas, condiciones 1-3 y 5, veto de test sobre el elegible de menor pérdida."""
    if not rows:
        return {"finalists": {}, "adopted": None, "note": "ningún candidato pasó el filtro"}
    ph = holm({n: r["dm_p"] for n, r in rows.items()})
    m_global = n_prev + len(rows)
    for n, r in rows.items():
        r["dm_p_holm"] = ph[n]
        r["dm_p_bonferroni_global"] = float(min(1.0, (r["dm_p"] if np.isfinite(r["dm_p"]) else 1.0) * m_global))
        r["cond1"] = bool(r["loss"] < r["best_baseline_loss"])
        r["cond2"] = bool(r["dm_p_holm"] < 0.10)
        r["cond3"] = bool(r["loss_2010_2020"] <= r["production_loss_2010_2020"])
    elig = [n for n, r in rows.items() if r["cond1"] and r["cond2"] and r["cond3"] and r["cond5"]]
    veto, adopted = None, None
    if elig:
        cand = min(elig, key=lambda n: rows[n]["loss"])
        veto = {"candidate": cand, **_test_veto(dfs[cand], prod, lossf)}
        adopted = cand if veto["passes"] else None
    log.info("%s: elegibles %s · veto %s · adoptado %s", key, elig, veto, adopted)
    return {"finalists": rows, "eligible_1_3_5": elig, "test_veto": veto, "adopted": adopted, "m_global": m_global}


def decide_vol(d: pd.DataFrame, F: dict, store: list) -> tuple[dict, dict]:
    from src.research.r6_decide import _mde_pct
    prod = _production_risk("vol")["pred"]
    base = vol_baselines(d)
    rows, dfs = {}, {}
    for name, spec in F.items():
        df = run_har(d, "eval", spec["variant"], spec["alpha"])
        dfs[name] = df
        m = window_mask(df.index, "L_decision") & df["y"].notna().values
        idx = df.index[m]
        y = df.loc[idx, "y"].values
        lc = _sq(df.loc[idx, "pred"], y)
        bl = {n: _sq(s.reindex(idx).values, y) for n, s in base.items()}
        best = min(bl, key=lambda k: bl[k].mean())
        t = dm_test(lc, bl[best], H_VOL)
        l3c, l3p, n3 = _vs_production_2010_2020(df, prod, _sq)
        tt = window_mask(df.index, "test") & df["y"].notna().values
        it = df.index[tt]
        t_test_ref = dm_test(_sq(df.loc[it, "pred"], df.loc[it, "y"]),
                             _sq(base[best].reindex(it).values, df.loc[it, "y"].values), H_VOL)
        rows[name] = {"protocol": "L", **spec, "decision_window": WIN["L_decision"], "n": int(len(idx)),
                      "n_eff": int(len(idx) // H_VOL), "loss": float(lc.mean()), "best_baseline": best,
                      "best_baseline_loss": float(bl[best].mean()),
                      "baseline_losses": {k: float(x.mean()) for k, x in bl.items()},
                      "pct_vs_best_baseline": t["pct"], "r2_vs_best_baseline": float(1 - lc.sum() / bl[best].sum()),
                      "dm_p": t["p"], "mde_pct": _mde_pct(lc - bl[best], float(bl[best].mean()), H_VOL),
                      "loss_2010_2020": l3c, "production_loss_2010_2020": l3p, "n_2010_2020": n3,
                      "r2_vs_production_2010_2020": float(1 - l3c / l3p),
                      "mz_slope_decision": _mz_slope(df.loc[idx, "pred"], y),
                      "test_pct_vs_reference": t_test_ref["pct"], "test_dm_p_vs_reference": t_test_ref["p"]}
        rows[name]["cond5"] = bool(rows[name]["mz_slope_decision"] > 0)
        st = df[["pred", "y"]].copy()
        st["line"], st["name"] = "vol60", name
        store.append(st.reset_index())
    return _finish(rows, dfs, prod, _sq, N_PREVIOUS["vol60"], "vol60"), dfs


def decide_range(d: pd.DataFrame, spec: dict) -> dict:
    """H8-1b: rango del 80 % escalado con la volatilidad de `r8_har_rv_L` frente a los cuantiles incondicionales
    expansivos desde 1955 (réplica de `risk._range_candidates` con el protocolo L)."""
    from src.baselines.baselines import historical_mean_predictions
    from src.models.risk import pinball
    lo_q, hi_q = get_model_config()["block_a"]["range_quantiles"]
    start = pd.Timestamp(blocke.prot("L")["train_start"])
    har = run_har(d, "all", spec["variant"], spec["alpha"])
    y = d[f"ret_{H_VOL}"]
    known = y.where(d.index >= start).shift(H_VOL)
    unc_lo, unc_hi = known.expanding(min_periods=250).quantile(lo_q), known.expanding(min_periods=250).quantile(hi_q)
    mu = historical_mean_predictions(y, H_VOL, start=start)
    base = pd.DataFrame({"y": y.reindex(har.index), "end_date": har["end_date"], "fold": har["fold"],
                         "mu": mu.reindex(har.index), "sigma": np.exp(har["pred"]) * np.sqrt(H_VOL / 252)})
    base["u"] = (base["y"] - base["mu"]) / base["sigma"]
    z_lo, z_hi = pd.Series(np.nan, index=base.index), pd.Series(np.nan, index=base.index)
    for fold in sorted(base["fold"].unique()):
        m = (base["fold"] == fold).values
        past = base[(base["end_date"] < base.index[m].min()) & base["u"].notna()]
        if len(past) >= 500:
            z_lo[m], z_hi[m] = np.quantile(past["u"], lo_q), np.quantile(past["u"], hi_q)
        else:
            z_lo[m], z_hi[m] = -1.2816, 1.2816
    cand = pd.DataFrame({"lo": base["mu"] + base["sigma"] * z_lo, "hi": base["mu"] + base["sigma"] * z_hi,
                         "y": base["y"]})
    ref = pd.DataFrame({"lo": unc_lo.reindex(base.index), "hi": unc_hi.reindex(base.index), "y": base["y"]})

    def pl(df):
        return pinball(df["y"].values, df["lo"].values, lo_q) + pinball(df["y"].values, df["hi"].values, hi_q)

    def cov(df):
        return float(np.mean((df["y"] >= df["lo"]) & (df["y"] <= df["hi"])))

    m = window_mask(cand.index, "L_decision") & cand["y"].notna().values & ref["lo"].notna().values
    t = dm_test(pl(cand[m]), pl(ref[m]), H_VOL)
    prod = _production_risk("range")
    prod_df = pd.DataFrame({"lo": prod["q_lo"], "hi": prod["q_hi"]})
    out = {"n": int(m.sum()), "pinball": float(pl(cand[m]).mean()), "ref_pinball": float(pl(ref[m]).mean()),
           "pct_vs_reference": t["pct"], "dm_p": t["p"], "coverage_decision": cov(cand[m])}
    res = {}
    for wname in ("S_decision", "test"):
        mw = window_mask(cand.index, wname) & cand["y"].notna().values
        iw = cand.index[mw].intersection(prod_df.dropna().index)
        c, p = cand.loc[iw], prod_df.loc[iw].assign(y=cand.loc[iw, "y"])
        res[wname] = {"n": int(len(iw)), "pinball": float(pl(c).mean()), "production_pinball": float(pl(p).mean()),
                      "coverage": cov(c), "production_coverage": cov(p)}
    out["vs_production_2010_2020"], out["test"] = res["S_decision"], res["test"]
    out["cond1"] = bool(out["pinball"] < out["ref_pinball"])
    out["cond2"] = bool(out["dm_p"] < 0.10)
    out["cond3"] = bool(res["S_decision"]["pinball"] <= res["S_decision"]["production_pinball"])
    out["cond5_coverage"] = bool(abs(out["coverage_decision"] - (hi_q - lo_q)) <= 0.05)
    out["test_veto_passes"] = bool(res["test"]["pinball"] < res["test"]["production_pinball"])
    out["adopted"] = bool(out["cond1"] and out["cond2"] and out["cond3"] and out["cond5_coverage"]
                          and out["test_veto_passes"])
    return out


def _clf_rows(d, F, run, P_of, h, prod, store, line) -> tuple[dict, dict]:
    from src.research.r6_decide import _cal_slope, _mde_pct
    from src.research.r6_phase import _ext_baselines
    rows, dfs = {}, {}
    for name, spec in F.items():
        P = P_of(spec)
        df = run(spec)
        dfs[name] = df
        m = window_mask(df.index, f"{P}_decision") & df["y"].notna().values
        idx = df.index[m]
        y = df.loc[idx, "y"].values
        lc = ll_vec(df.loc[idx, "pred"].values, y)
        bases = {"zero": np.full(len(idx), 0.5)}
        if line == "now20":
            # frecuencia del pliegue (hist(in-fold)) recalculada con la misma partición
            bases["hist(in-fold)"] = run_base_expanding(d, P, h).reindex(idx).values
        else:
            bases["hist(in-fold)"] = df.loc[idx, "base"].values
        for bn, s in _ext_baselines(h, P, "clf").items():
            vv = s.reindex(idx).values
            if np.isfinite(vv).all():
                bases[bn] = vv
        bl = {bn: ll_vec(vv, y) for bn, vv in bases.items()}
        best = min(bl, key=lambda k: bl[k].mean())
        t = dm_test(lc, bl[best], h)
        own = ll_vec(df.loc[idx, "base"].values, y)
        t_own = dm_test(lc, own, h)
        l3c, l3p, n3 = _vs_production_2010_2020(df, prod, ll_vec)
        mt = window_mask(df.index, "test") & df["y"].notna().values
        it = df.index[mt]
        t_test_own = dm_test(ll_vec(df.loc[it, "pred"].values, df.loc[it, "y"].values),
                             ll_vec(df.loc[it, "base"].values, df.loc[it, "y"].values), h)
        r = {"protocol": P, **spec, "decision_window": WIN[f"{P}_decision"], "n": int(len(idx)),
             "n_eff": int(len(idx) // h), "loss": float(lc.mean()), "best_baseline": best,
             "best_baseline_loss": float(bl[best].mean()), "baseline_losses": {k: float(x.mean()) for k, x in bl.items()},
             "pct_vs_best_baseline": t["pct"], "dm_p": t["p"],
             "pct_vs_direct_reference": t_own["pct"], "dm_p_vs_direct_reference": t_own["p"],
             "mde_pct": _mde_pct(lc - bl[best], float(bl[best].mean()), h),
             "loss_2010_2020": l3c, "production_loss_2010_2020": l3p, "n_2010_2020": n3,
             "test_pct_vs_direct_reference": t_test_own["pct"], "test_dm_p_vs_direct_reference": t_test_own["p"]}
        if line == "base60":
            # Condición 5 sustituida: ECE de decisión no peor que el de producción en las fechas con producción.
            pv = prod.reindex(idx).values
            ok = np.isfinite(pv)
            r["ece_decision"] = _ece(df.loc[idx, "pred"].values[ok], y[ok])
            r["production_ece_decision"] = _ece(pv[ok], y[ok])
            r["ece_dates"] = [str(idx[ok].min().date()), str(idx[ok].max().date())]
            r["cond5"] = bool(r["ece_decision"] <= r["production_ece_decision"])
        else:
            r["cal_slope_decision"] = float(_cal_slope(df.loc[idx, "pred"].values, y))
            r["cond5"] = bool(r["cal_slope_decision"] > 0)
            dev = np.abs(df.loc[idx, "pred"].values - df.loc[idx, "base"].values)
            r["mean_abs_shift_pts"] = float(100 * dev.mean())
            r["frac_days_shift_ge_5pts"] = float(np.mean(dev >= 0.05))
            r["coef_by_fold"] = {str(k): float(g["coef"].iloc[0]) for k, g in df.groupby("fold")}
        rows[name] = r
        st = df[["pred", "base", "y"]].copy()
        st["line"], st["name"] = line, name
        store.append(st.reset_index())
    return rows, dfs


def run_base_expanding(d: pd.DataFrame, P: str, h: int) -> pd.Series:
    """Frecuencia de subidas del pliegue (expansiva) para un horizonte cualquiera: el baseline hist(in-fold)."""
    ycol = f"up_{h}"
    yall = d[ycol].to_numpy(dtype=float)
    parts = []
    for fold in _folds(d, P, "eval"):
        tr, te = _split(d, fold, h, P, ycol)
        if len(tr) < 500 or len(te) == 0:
            continue
        parts.append(pd.Series(float(np.mean(yall[tr])), index=d.index[te]))
    return pd.concat(parts)


def _check_logistic_matches_production(df: pd.DataFrame) -> dict:
    """La logística reentrenada debe reproducir el backtest estándar (diferencias solo por la versión de datos)."""
    o = read_parquet(path("data_processed") / "backtest" / "oos_predictions.parquet")
    o["date"] = pd.to_datetime(o["date"])
    s = o[(o["model"] == "logistic") & (o["horizon"] == H_NOW) & (o["task"] == "clf")].set_index("date")["pred_none"]
    idx = df.index.intersection(s.index)
    diff = np.abs(df.loc[idx, "base"].values - s.loc[idx].values)
    return {"n": int(len(idx)), "max_abs_diff": float(diff.max()), "mean_abs_diff": float(diff.mean())}


def stage_decide(d: pd.DataFrame | None = None) -> dict:
    d = load_data() if d is None else d
    fin = load_frozen()
    store = []
    out = {"generated_at_utc": utc_now_str(), "sha256_finalists": fin["sha256"]}
    out["vol60"], vol_dfs = decide_vol(d, fin["vol60"], store)
    if out["vol60"].get("adopted"):
        out["range60"] = decide_range(d, fin["vol60"][out["vol60"]["adopted"]])
    else:
        out["range60"] = {"note": "no se evalúa: H8-1 no se adopta (ROUND8_PREREGISTRATION.md §5)"}
    rows, dfs = _clf_rows(d, fin["base60"], lambda s: run_base(d, s["protocol"], "eval", s["variant"]),
                          lambda s: s["protocol"], H_BASE, _production_clf(H_BASE), store, "base60")
    out["base60"] = _finish(rows, dfs, _production_clf(H_BASE), ll_vec, N_PREVIOUS["clf60"], "base60")
    now_cache = {}

    def _run_now(_s):
        now_cache["df"] = run_now20(d, "eval")
        return now_cache["df"]

    rows, dfs = _clf_rows(d, fin["now20"], _run_now, lambda s: "S", H_NOW, _production_clf(H_NOW), store, "now20")
    out["now20"] = _finish(rows, dfs, _production_clf(H_NOW), ll_vec, N_PREVIOUS["clf20"], "now20")
    if "df" in now_cache:
        out["now20"]["check_logistic_vs_standard_backtest"] = _check_logistic_matches_production(now_cache["df"])
    if store:
        write_parquet(pd.concat(store, ignore_index=True), EVAL_PARQUET)
    write_json(out, r8_path("decision.json"))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Comprobaciones post hoc (no deciden nada; ver ROUND8_REPORT.md)
# ---------------------------------------------------------------------------------------------------------------

def stage_posthoc(d: pd.DataFrame | None = None) -> dict:
    """Línea 1 por décadas y frente al HAR con VIX del protocolo S (candidato del bloque A no adoptado por potencia)."""
    d = load_data() if d is None else d
    e = read_parquet(EVAL_PARQUET)
    e["date"] = pd.to_datetime(e["date"])
    v = e[(e["line"] == "vol60") & e["y"].notna()].set_index("date")
    base = vol_baselines(d)
    prod = _production_risk("vol")["pred"]
    r = read_parquet(path("data_processed") / "backtest" / "risk_oos.parquet")
    r["date"] = pd.to_datetime(r["date"])
    har_s = r[(r["horizon"] == H_VOL) & (r["target"] == "vol") & (r["model"] == "har")].set_index("date")["pred"]
    out = {"generated_at_utc": utc_now_str(), "by_decade": {}, "vs_har_vix_S": {}}
    for a, b in (("1990", "1999"), ("2000", "2009"), ("2010", "2020"), ("2021", "2026")):
        w = v.loc[a:b]
        lc = _sq(w["pred"], w["y"])
        row = {"n": int(len(w))}
        for n, s in base.items():
            t = dm_test(lc, _sq(s.reindex(w.index).values, w["y"].values), H_VOL)
            row[f"pct_vs_{n}"], row[f"dm_p_vs_{n}"] = t["pct"], t["p"]
        pv = prod.reindex(w.index)
        if pv.notna().all():
            t = dm_test(lc, _sq(pv.values, w["y"].values), H_VOL)
            row["pct_vs_production"], row["dm_p_vs_production"] = t["pct"], t["p"]
        out["by_decade"][f"{a}-{b}"] = row
    for a, b in (("2010", "2020"), ("2021", "2026")):
        w = v.loc[a:b]
        hs = har_s.reindex(w.index)
        ok = hs.notna().values
        lc, lh = _sq(w["pred"].values[ok], w["y"].values[ok]), _sq(hs.values[ok], w["y"].values[ok])
        t = dm_test(lc, lh, H_VOL)
        out["vs_har_vix_S"][f"{a}-{b}"] = {"n": int(ok.sum()), "mse_r8": float(lc.mean()), "mse_har_vix_S": float(lh.mean()),
                                           "pct_r8_vs_har_vix_S": t["pct"], "dm_p": t["p"]}
    write_json(out, r8_path("posthoc.json"))
    log.info("Post hoc guardado: %d décadas, %d ventanas frente al HAR con VIX", len(out["by_decade"]),
             len(out["vs_har_vix_S"]))
    return out
