"""Ronda 7: la sesión asiática como desplazamiento de un parámetro sobre la frecuencia base (5, 20 y 60 sesiones).

Reglas en `docs/ROUND7_PREREGISTRATION.md`. Solo investigación: nada de producción importa este módulo.

- Dirección: logit P = logit(b) + θ·z, con b = frecuencia de subidas del entrenamiento del pliegue (offset fijo) y θ
  estimado por máxima verosimilitud en el pliegue.
- Retorno: E[r_h] = media del entrenamiento + γ·z (MCO sobre el retorno centrado).
- Señal z, cuatro variantes {sin ortogonalizar, ortogonalizada} × {sin escalar, escalada por la volatilidad}:
  a = `asia_mean_ret` (sesión asiática posterior al cierre de t); ortogonalizada = a − β̂·r_t (β̂ por MCO en el pliegue);
  escalada = / (rv_20/√252). Estandarizada con el entrenamiento del pliegue y recortada a ±6; sin dato, z = 0.
- Pliegues, purgado y ventanas: los de la ronda 6 (`r6_models.folds`).
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from src.models import blocke
from src.research import r6_models as M
from src.research.r6_common import WIN, dm_test, holm, ll_vec, window_mask
from src.utils.config import path
from src.utils.io import read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger
from src.validation.splits import train_test_indices

log = get_logger(__name__)
R7_DIR = path("reports") / "experiments" / "round7"
EVAL_PARQUET = path("data_processed") / "backtest" / "round7_eval.parquet"
TUNE_PARQUET = path("data_processed") / "backtest" / "round7_tune.parquet"
HS = (5, 20, 60)
PROTOCOLS = ("S", "L")
VARIANTS = {"raw": (False, False), "raw_vol": (False, True), "orth": (True, False), "orth_vol": (True, True)}
TASKS = {"clf": "up_{h}", "reg": "ret_{h}"}
# Candidatos de dirección evaluados antes: rondas 1-4 (selection.json) + ronda 5 (9) + finalistas de la ronda 6
N_PREVIOUS = {5: 54 + 1, 20: 54 + 2, 60: 54 + 3}
Z_CLIP = 6.0


def r7_path(name: str):
    R7_DIR.mkdir(parents=True, exist_ok=True)
    return R7_DIR / name


def _sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_offset_logit(offset: np.ndarray | float, z: np.ndarray, y: np.ndarray, n_iter: int = 100) -> float:
    """θ de máxima verosimilitud en logit P = offset + θ·z (Newton en una dimensión; la verosimilitud es cóncava)."""
    off = np.broadcast_to(np.asarray(offset, float), z.shape)
    th = 0.0
    for _ in range(n_iter):
        p = _sigmoid(off + th * z)
        g = float(np.sum((y - p) * z))
        hess = float(np.sum(p * (1 - p) * z * z))
        if hess <= 1e-12:
            break
        step = g / hess
        th += step
        if abs(step) < 1e-10:
            break
    return float(th)


def signal(data: pd.DataFrame, tr: np.ndarray, te: np.ndarray, orth: bool, vol: bool) -> tuple[np.ndarray, np.ndarray, dict]:
    """Señal z de entrenamiento y de prueba con parámetros estimados solo en `tr`."""
    a = data["asia_mean_ret"].values.astype(float)
    r = data["logret_1"].values.astype(float)
    s = data["rv_20"].values.astype(float) / np.sqrt(252)
    info = {"beta_orth": 0.0}
    if orth:
        ok = np.isfinite(a[tr]) & np.isfinite(r[tr])
        if ok.sum() > 100:
            info["beta_orth"] = float(np.cov(a[tr][ok], r[tr][ok])[0, 1] / np.var(r[tr][ok], ddof=1))

    def raw(rows):
        x = a[rows].copy()
        if orth:
            x = x - info["beta_orth"] * r[rows]
        if vol:
            with np.errstate(divide="ignore", invalid="ignore"):
                x = x / np.where(s[rows] > 0, s[rows], np.nan)
        return x

    xtr, xte = raw(tr), raw(te)
    sd = float(np.nanstd(xtr))
    info["sd"] = sd
    ztr = np.clip(np.nan_to_num(xtr / sd), -Z_CLIP, Z_CLIP)
    zte = np.clip(np.nan_to_num(xte / sd), -Z_CLIP, Z_CLIP)
    info["frac_missing_test"] = float(np.mean(~np.isfinite(xte)))
    return ztr, zte, info


def run_variant(data: pd.DataFrame, P: str, h: int, phase: str, task: str, variant: str) -> pd.DataFrame:
    """Predicciones OOS de una variante. `base` es la frecuencia (o media) del pliegue: el baseline hist(in-fold)."""
    p = blocke.prot(P)
    ycol = TASKS[task].format(h=h)
    y = data[ycol].values.astype(float)
    idx = data.index
    orth, vol = VARIANTS[variant]
    rows = []
    for fold in M.folds(data, P, phase):
        tr, te = train_test_indices(idx, fold, h, M.emb(), p["train_start"])
        tr = tr[~np.isnan(y[tr])]
        if len(tr) < 500 or len(te) == 0:
            continue
        ztr, zte, info = signal(data, tr, te, orth, vol)
        if task == "clf":
            b = float(y[tr].mean())
            coef = fit_offset_logit(_logit(b), ztr, y[tr])
            pred = _sigmoid(_logit(b) + coef * zte)
        else:
            b = float(y[tr].mean())
            yc = y[tr] - b
            den = float(np.sum(ztr * ztr))
            coef = float(np.sum(ztr * yc) / den) if den > 0 else 0.0
            pred = b + coef * zte
        df = pd.DataFrame({"pred": pred, "base": b, "z": zte, "coef": coef,
                           "beta_orth": info["beta_orth"]}, index=idx[te])
        df["fold"] = fold.label
        rows.append(df)
    res = pd.concat(rows)
    res["y"] = data[ycol].reindex(res.index)
    res["end_date"] = data[f"end_date_{h}"].reindex(res.index)
    return res


def _loss(pred, y, task: str) -> np.ndarray:
    return ll_vec(pred, y) if task == "clf" else (np.asarray(y, float) - np.asarray(pred, float)) ** 2


def load_data() -> pd.DataFrame:
    return M.load_r6_data()


# ---------------------------------------------------------------------------------------------------------------
# Fase de ajuste: elección de variante, filtro anidado y congelación
# ---------------------------------------------------------------------------------------------------------------

def stage_tune(data: pd.DataFrame | None = None) -> dict:
    from src.research.r6_phase import _best_baseline
    data = load_data() if data is None else data
    out = {"generated_at_utc": utc_now_str(), "direction": {}, "return": {}, "control_h1": {}}
    store = []
    for task in ("clf", "reg"):
        key = "direction" if task == "clf" else "return"
        for h in HS:
            out[key][str(h)] = {}
            for P in PROTOCOLS:
                res = {}
                for v in VARIANTS:
                    df = run_variant(data, P, h, "tune", task, v)
                    m = df["y"].notna().values
                    lc = _loss(df["pred"].values[m], df["y"].values[m], task)
                    lb = _loss(df["base"].values[m], df["y"].values[m], task)
                    res[v] = {"n": int(m.sum()), "loss": float(lc.mean()), "base_loss": float(lb.mean()),
                              "pct_vs_base": float(100 * (lc.mean() / lb.mean() - 1)),
                              "coef_by_fold": {str(k): float(g["coef"].iloc[0]) for k, g in df.groupby("fold")}}
                    st = df[["pred", "base", "y"]].copy()
                    st["variant"], st["protocol"], st["horizon"], st["task"] = v, P, h, task
                    store.append(st.reset_index().rename(columns={"index": "date"}))
                best = min(res, key=lambda k: res[k]["loss"])
                dfb = run_variant(data, P, h, "tune", task, best)
                dfb = dfb[dfb["y"].notna()]
                own = pd.DataFrame({"pred": dfb["base"]})
                bb, bbl, bl = _best_baseline(dfb, own, h, P, task)
                out[key][str(h)][P] = {"variants": res, "chosen": best,
                                       "passes_filter": bool(res[best]["loss"] < res[best]["base_loss"]),
                                       "best_baseline_tune": bb, "best_baseline_tune_loss": bbl,
                                       "pct_vs_best_baseline_tune": float(100 * (res[best]["loss"] / bbl - 1)),
                                       "baseline_losses_tune": bl}
                log.info("ajuste %s h=%d %s: variante %s, Δ base %.3f %%, filtro %s", task, h, P, best,
                         res[best]["pct_vs_base"], out[key][str(h)][P]["passes_filter"])
    # Control positivo a 1 sesión (no decide nada)
    for P in PROTOCOLS:
        out["control_h1"][P] = {}
        for v in VARIANTS:
            df = run_variant(data, P, 1, "tune", "clf", v)
            m = df["y"].notna().values
            lc, lb = ll_vec(df["pred"].values[m], df["y"].values[m]), ll_vec(df["base"].values[m], df["y"].values[m])
            t = dm_test(lc, lb, 1)
            out["control_h1"][P][v] = {"pct_vs_base": t["pct"], "dm_p": t["p"], "n": int(m.sum())}
    write_parquet(pd.concat(store, ignore_index=True), TUNE_PARQUET)
    write_json(out, r7_path("tune_results.json"))
    fin = freeze_finalists(out)
    log.info("Finalistas congelados: %s", fin["sha256"])
    return out


def _sha(obj: dict) -> str:
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


def freeze_finalists(tune: dict) -> dict:
    fin = {"frozen_at_utc": utc_now_str(), "direction": {}, "return": {}}
    for key in ("direction", "return"):
        for h, byP in tune[key].items():
            fin[key][h] = {f"r7_nowcast_{P}": {"protocol": P, "variant": r["chosen"]}
                           for P, r in byP.items() if r["passes_filter"]}
    fin["sha256"] = _sha({k: v for k, v in fin.items() if k != "sha256"})
    write_json(fin, r7_path("finalists.json"))
    return fin


def load_frozen() -> dict:
    fin = json.loads(r7_path("finalists.json").read_text(encoding="utf-8"))
    sha = fin.pop("sha256")
    if _sha(fin) != sha:
        raise RuntimeError("finalists.json de la ronda 7 ha cambiado desde que se congeló")
    fin["sha256"] = sha
    return fin


# ---------------------------------------------------------------------------------------------------------------
# Fase de decisión (regla de la ronda 6, §6)
# ---------------------------------------------------------------------------------------------------------------

def _production(h: int, task: str) -> pd.Series:
    sel = json.loads((path("models") / "selection.json").read_text(encoding="utf-8"))["selection"][str(h)]
    name = sel["clf_model"] if task == "clf" else sel["reg_model"]
    o = read_parquet(path("data_processed") / "backtest" / "oos_predictions.parquet")
    o["date"] = pd.to_datetime(o["date"])
    s = o[(o["model"] == name) & (o["horizon"] == h) & (o["task"] == task)].set_index("date")
    col = "pred_none" if task == "clf" and "pred_none" in s else "pred"
    return s[col]


def stage_decide(data: pd.DataFrame | None = None) -> dict:
    from src.research.r6_decide import _cal_slope, _mde_pct
    from src.research.r6_phase import _ext_baselines
    data = load_data() if data is None else data
    fin = load_frozen()
    out = {"sha256_finalists": fin["sha256"], "direction": {}, "return": {}}
    store = []
    for key, task in (("direction", "clf"), ("return", "reg")):
        for h_str, F in fin[key].items():
            h = int(h_str)
            prod = _production(h, task)
            rows, dfs = {}, {}
            for name, spec in F.items():
                P, v = spec["protocol"], spec["variant"]
                df = run_variant(data, P, h, "eval", task, v)
                dfs[name] = df
                dwin = WIN[f"{P}_decision"]
                m = window_mask(df.index, dwin) & df["y"].notna().values
                idx = df.index[m]
                y = df.loc[idx, "y"].values
                lc = _loss(df.loc[idx, "pred"].values, y, task)
                bases = {"hist(in-fold)": df.loc[idx, "base"].values,
                         "zero": np.full(len(idx), 0.5 if task == "clf" else 0.0)}
                for bn, s in _ext_baselines(h, P, task).items():
                    vv = s.reindex(idx).values
                    if np.isfinite(vv).all():
                        bases[bn] = vv
                bl = {bn: _loss(vv, y, task) for bn, vv in bases.items()}
                best = min(bl, key=lambda k: bl[k].mean())
                t = dm_test(lc, bl[best], h)
                t_own = dm_test(lc, bl["hist(in-fold)"], h)
                m3 = window_mask(df.index, WIN["S_decision"]) & df["y"].notna().values
                i3 = df.index[m3]
                pv = prod.reindex(i3).values
                ok3 = np.isfinite(pv)
                l3c = _loss(df.loc[i3, "pred"].values[ok3], df.loc[i3, "y"].values[ok3], task).mean()
                l3p = _loss(pv[ok3], df.loc[i3, "y"].values[ok3], task).mean()
                mt = window_mask(df.index, WIN["test"]) & df["y"].notna().values
                it = df.index[mt]
                yt = df.loc[it, "y"].values
                lt_c = _loss(df.loc[it, "pred"].values, yt, task)
                lt_b = _loss(df.loc[it, "base"].values, yt, task)
                t_test_own = dm_test(lt_c, lt_b, h)
                r = {"protocol": P, "variant": v, "decision_window": dwin, "n": int(len(idx)),
                     "n_eff": int(len(idx) // h), "loss": float(lc.mean()), "best_baseline": best,
                     "best_baseline_loss": float(bl[best].mean()),
                     "baseline_losses": {k: float(x.mean()) for k, x in bl.items()},
                     "pct_vs_best_baseline": t["pct"], "dm_p": t["p"],
                     "pct_vs_own_base": t_own["pct"], "dm_p_vs_own_base": t_own["p"],
                     "mde_pct": _mde_pct(lc - bl[best], float(bl[best].mean()), h),
                     "loss_2010_2020": float(l3c), "production_loss_2010_2020": float(l3p),
                     "test_pct_vs_own_base": t_test_own["pct"], "test_dm_p_vs_own_base": t_test_own["p"],
                     "coef_by_fold": {str(k): float(g["coef"].iloc[0]) for k, g in df.groupby("fold")}}
                if task == "clf":
                    r["cal_slope_decision"] = float(_cal_slope(df.loc[idx, "pred"].values, y))
                    dev = np.abs(df.loc[idx, "pred"].values - df.loc[idx, "base"].values)
                    r["frac_days_shift_ge_5pts"] = float(np.mean(dev >= 0.05))
                    r["mean_abs_shift_pts"] = float(100 * dev.mean())
                rows[name] = r
                st = df[["pred", "base", "y", "z"]].copy()
                st["name"], st["horizon"], st["task"] = name, h, task
                store.append(st.reset_index().rename(columns={"index": "date"}))
            if not rows:
                out[key][h_str] = {"finalists": {}, "adopted": None, "note": "ningún candidato pasó el filtro"}
                continue
            ph = holm({n: r["dm_p"] for n, r in rows.items()})
            m_global = N_PREVIOUS[h] + len(rows)
            for n, r in rows.items():
                r["dm_p_holm"] = ph[n]
                r["dm_p_bonferroni_global"] = float(min(1.0, r["dm_p"] * m_global)) if task == "clf" else None
                r["cond1"] = bool(r["loss"] < r["best_baseline_loss"])
                r["cond2"] = bool(r["dm_p_holm"] < 0.10)
                r["cond3"] = bool(r["loss_2010_2020"] <= r["production_loss_2010_2020"])
                r["cond5"] = bool(r.get("cal_slope_decision", 1.0) > 0)
            elig = [n for n, r in rows.items() if r["cond1"] and r["cond2"] and r["cond3"] and r["cond5"]]
            adopted, veto = None, None
            if elig:
                cand = min(elig, key=lambda n: rows[n]["loss"])
                df = dfs[cand]
                mt = window_mask(df.index, WIN["test"]) & df["y"].notna().values
                it = df.index[mt]
                pv = prod.reindex(it).values
                ok = np.isfinite(pv)
                lt = _loss(df.loc[it, "pred"].values[ok], df.loc[it, "y"].values[ok], task).mean()
                lp = _loss(pv[ok], df.loc[it, "y"].values[ok], task).mean()
                veto = {"candidate": cand, "test_loss": float(lt), "production_test_loss": float(lp),
                        "pct": float(100 * (lt / lp - 1)), "passes": bool(lt < lp)}
                adopted = cand if veto["passes"] else None
            out[key][h_str] = {"finalists": rows, "eligible_1_3_5": elig, "test_veto": veto, "adopted": adopted,
                               "m_global": m_global if task == "clf" else None}
            log.info("%s h=%d: elegibles %s · veto %s · adoptado %s", key, h, elig, veto, adopted)
    if store:
        write_parquet(pd.concat(store, ignore_index=True), EVAL_PARQUET)
    write_json(out, r7_path("decision.json"))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Comprobaciones post hoc del finalista adoptado (no deciden nada; ver ROUND7_REPORT.md)
# ---------------------------------------------------------------------------------------------------------------

def stage_robustness(data: pd.DataFrame | None = None) -> dict:
    """Año a año, sin 2020, placebo con la sesión asiática ANTERIOR al cierre de t (ya reflejada en ese cierre) y la
    misma variante en una década que el finalista S no vio (1990-1999, entrenando desde 1955)."""
    data = load_data() if data is None else data
    fin = load_frozen()
    out = {}
    for key, task in (("direction", "clf"), ("return", "reg")):
        for h_str, F in fin[key].items():
            h = int(h_str)
            if h != 5:
                continue
            prod = _production(h, task)
            for name, spec in F.items():
                P, v = spec["protocol"], spec["variant"]
                df = run_variant(data, P, h, "eval", task, v)
                df = df[df["y"].notna()]
                pv = prod.reindex(df.index)
                ok = pv.notna()
                d = df[ok]
                lc = _loss(d["pred"].values, d["y"].values, task)
                lp = _loss(pv[ok].values, d["y"].values, task)
                lb = _loss(d["base"].values, d["y"].values, task)
                yr = d.index.year
                by_year = {}
                for y_ in sorted(set(yr)):
                    m = yr == y_
                    by_year[str(y_)] = {"pct_vs_production": float(100 * (lc[m].mean() / lp[m].mean() - 1)),
                                        "pct_vs_own_base": float(100 * (lc[m].mean() / lb[m].mean() - 1)),
                                        "n": int(m.sum())}
                dec = (d.index >= "2010-01-01") & (d.index <= "2020-12-31")
                no2020 = dec & (yr != 2020)
                res = {"by_year": by_year,
                       "frac_years_better_than_production_2010_2020":
                           float(np.mean([by_year[str(y_)]["pct_vs_production"] < 0 for y_ in range(2010, 2021)])),
                       "decision_excl_2020": dm_test(lc[no2020], lp[no2020], h)}
                # Placebo: sesión asiática del día anterior (ya incorporada al cierre de t)
                dp = data.copy()
                dp["asia_mean_ret"] = dp["asia_mean_ret"].shift(1)
                pl = run_variant(dp, P, h, "eval", task, v)
                pl = pl[pl["y"].notna()]
                mp = window_mask(pl.index, WIN[f"{P}_decision"])
                res["placebo_prev_session_decision"] = dm_test(_loss(pl["pred"].values[mp], pl["y"].values[mp], task),
                                                               _loss(pl["base"].values[mp], pl["y"].values[mp], task), h)
                # Década no vista por el finalista S: misma variante con el protocolo L (entrenamiento desde 1955)
                if P == "S":
                    dl = run_variant(data, "L", h, "eval", task, v)
                    dl = dl[dl["y"].notna()]
                    m90 = window_mask(dl.index, ("1990-01-01", "1999-12-31"))
                    res["same_variant_L_1990_1999_vs_own_base"] = dm_test(
                        _loss(dl["pred"].values[m90], dl["y"].values[m90], task),
                        _loss(dl["base"].values[m90], dl["y"].values[m90], task), h)
                    m_dec = window_mask(dl.index, WIN["L_decision"])
                    res["same_variant_L_1990_2020_vs_own_base"] = dm_test(
                        _loss(dl["pred"].values[m_dec], dl["y"].values[m_dec], task),
                        _loss(dl["base"].values[m_dec], dl["y"].values[m_dec], task), h)
                out[f"{key}|{h}|{name}"] = res
                log.info("%s h=%d %s: placebo %s · sin 2020 %s", key, h, name,
                         res["placebo_prev_session_decision"], res["decision_excl_2020"])
    write_json(out, r7_path("robustness.json"))
    return out
