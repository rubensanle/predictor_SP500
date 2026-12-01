"""Comparación rigurosa de modelos frente a los baselines.

- Todas las comparaciones usan EXACTAMENTE las mismas fechas/observaciones (intersección).
- El "mejor baseline" se identifica en la ventana de validación y se mantiene en el test.
- La selección de producción usa solo la ventana de validación (log loss / MSE).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from src.calibration.calibrators import EPS
from src.evaluation.metrics import classification_metrics, regression_metrics, reliability_table
from src.evaluation.stats_tests import block_bootstrap_ci, clark_west, diebold_mariano
from src.models.factory import BASELINES
from src.utils.config import get_config, horizons, path
from src.utils.io import read_parquet

CLF_BASELINES = ["zero", "hist_mean", "logistic"]
REG_BASELINES = ["zero", "hist_mean", "linear"]


def windows() -> dict[str, tuple[pd.Timestamp, pd.Timestamp | None]]:
    v = get_config()["validation"]
    return {
        "tuning": (pd.Timestamp(v["oos_start"]), pd.Timestamp(v["tuning_end"])),
        "validation": (pd.Timestamp(v["tuning_end"]) + pd.Timedelta(days=1), pd.Timestamp(v["validation_end"])),
        "test": (pd.Timestamp(v["test_start"]), None),
    }


def load_oos() -> pd.DataFrame:
    df = read_parquet(path("data_processed") / "backtest" / "oos_predictions.parquet")
    df["date"] = pd.to_datetime(df["date"])
    return df


def candidate_name(model: str, calib: str) -> str:
    return model if calib == "none" else f"{model}+{calib}"


def is_baseline(cand: str) -> bool:
    return cand.split("+")[0] in BASELINES


def wide(long: pd.DataFrame, h: int, task: str, start=None, end=None, require_y: bool = True) -> pd.DataFrame:
    """Tabla ancha fecha x candidato con las mismas observaciones para todos."""
    df = long[(long["horizon"] == h) & (long["task"] == task)]
    if start is not None:
        df = df[df["date"] >= start]
    if end is not None:
        df = df[df["date"] <= end]
    cols = {}
    if task == "clf":
        for model, g in df.groupby("model"):
            g = g.set_index("date")
            if model in ("zero", "hist_mean", "hist_mean_long"):
                methods = ["none"]
            else:
                methods = [m for m in get_config()["calibration"]["methods"]
                           if f"pred_{m}" in g and g[f"pred_{m}"].notna().any()]
            for m in methods:
                cols[candidate_name(model, m)] = g[f"pred_{m}"]
    else:
        for model, g in df.groupby("model"):
            cols[model] = g.set_index("date")["pred"]
    if not cols:
        return pd.DataFrame()
    out = pd.DataFrame(cols)
    any_model = df.drop_duplicates("date").set_index("date")
    out["y"] = any_model["y"].reindex(out.index)
    out["end_date"] = any_model["end_date"].reindex(out.index)
    out["fold"] = any_model["fold"].reindex(out.index)
    cand_cols = [c for c in out.columns if c not in ("y", "end_date", "fold")]
    mask = out[cand_cols].notna().all(axis=1)
    if require_y:
        mask &= out["y"].notna()
    return out[mask].sort_index()


def candidates(w: pd.DataFrame) -> list[str]:
    return [c for c in w.columns if c not in ("y", "end_date", "fold")]


def _logloss_vec(p, y):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def best_baseline(w: pd.DataFrame, task: str) -> str:
    """Baseline con menor pérdida (log loss / MSE) en la ventana dada."""
    y = w["y"].values
    base = [c for c in candidates(w) if is_baseline(c)]
    if task == "clf":
        scores = {c: _logloss_vec(w[c].values, y).mean() for c in base}
    else:
        scores = {c: np.mean((y - w[c].values) ** 2) for c in base}
    return min(scores, key=scores.get)


def clf_table(w: pd.DataFrame, h: int, ref: str, n_boot: int = 300) -> pd.DataFrame:
    y = w["y"].values.astype(float)
    block = max(get_config()["evaluation"]["bootstrap_min_block"], 2 * h)
    ll_ref = _logloss_vec(w[ref].values, y)
    br_ref = (w[ref].values - y) ** 2
    rows = []
    for c in candidates(w):
        p = w[c].values
        m = classification_metrics(p, y)
        ll = _logloss_vec(p, y)
        br = (p - y) ** 2
        dm_ll = diebold_mariano(ll, ll_ref, h) if c != ref else {}
        dm_br = diebold_mariano(br, br_ref, h) if c != ref else {}
        row = {"candidate": c, "baseline": is_baseline(c), **m,
               "d_log_loss": m["log_loss"] - ll_ref.mean(), "d_brier": m["brier"] - br_ref.mean(),
               "d_accuracy": m["accuracy"] - classification_metrics(w[ref].values, y)["accuracy"],
               "dm_p_log_loss": dm_ll.get("p_value", np.nan), "dm_p_brier": dm_br.get("p_value", np.nan)}
        row["pct_d_log_loss"] = 100 * row["d_log_loss"] / ll_ref.mean()
        if c != ref and n_boot:
            pr = w[ref].values
            yi = y.astype(int)

            def auc_diff(idx):
                if len(np.unique(yi[idx])) < 2:
                    return np.nan
                a = roc_auc_score(yi[idx], p[idx]) if np.unique(p[idx]).size > 1 else 0.5
                b = roc_auc_score(yi[idx], pr[idx]) if np.unique(pr[idx]).size > 1 else 0.5
                return a - b

            row["auc_diff_ci"] = block_bootstrap_ci(auc_diff, len(y), block, n_boot)
            row["acc_diff_ci"] = block_bootstrap_ci(
                lambda idx: ((p[idx] > 0.5) == y[idx]).mean() - ((pr[idx] > 0.5) == y[idx]).mean(),
                len(y), block, n_boot)
        if n_boot:
            yi = y.astype(int)
            row["auc_ci"] = block_bootstrap_ci(
                lambda idx: roc_auc_score(yi[idx], p[idx]) if len(np.unique(yi[idx])) == 2 and
                np.unique(p[idx]).size > 1 else 0.5, len(y), block, n_boot)
        rows.append(row)
    return pd.DataFrame(rows).set_index("candidate")


def reg_table(w: pd.DataFrame, h: int, ref: str) -> pd.DataFrame:
    y = w["y"].values
    hist = w["hist_mean"].values if "hist_mean" in w else None
    se_ref = (y - w[ref].values) ** 2
    rows = []
    for c in candidates(w):
        p = w[c].values
        m = regression_metrics(p, y, hist)
        se = (y - p) ** 2
        row = {"candidate": c, "baseline": is_baseline(c), **m,
               "d_rmse": m["rmse"] - np.sqrt(se_ref.mean()), "d_mae": m["mae"] - np.mean(np.abs(y - w[ref].values)),
               "pct_d_mse": 100 * (se.mean() - se_ref.mean()) / se_ref.mean(),
               "dm_p_mse": diebold_mariano(se, se_ref, h).get("p_value", np.nan) if c != ref else np.nan}
        if hist is not None and c not in ("hist_mean", "zero"):
            row["cw_p_vs_hist_mean"] = clark_west(y, hist, p, h)["p_value"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("candidate")


def regimes(data: pd.DataFrame, index: pd.DatetimeIndex) -> pd.DataFrame:
    """Regímenes ex-ante (conocidos en t): tendencia por retorno de 60 sesiones y volatilidad por VIX."""
    ev = get_config()["evaluation"]["regimes"]
    r60 = np.exp(data["ret_60d"].reindex(index)) - 1
    vix = data["vix_level"].reindex(index)
    trend = np.where(r60 > ev["trend_threshold"], "alcista",
                     np.where(r60 < -ev["trend_threshold"], "bajista", "lateral"))
    vol = np.where(vix > ev["vix_high"], "vol_alta", np.where(vix < ev["vix_low"], "vol_baja", "vol_media"))
    return pd.DataFrame({"trend": trend, "vol": vol}, index=index)


def grouped_metric(w: pd.DataFrame, groups: pd.Series, task: str, cands: list[str]) -> pd.DataFrame:
    rows = []
    for g, idx in w.groupby(groups.reindex(w.index).values).groups.items():
        sub = w.loc[idx]
        if len(sub) < 20:
            continue
        row = {"group": g, "n": len(sub)}
        for c in cands:
            if task == "clf":
                m = classification_metrics(sub[c].values, sub["y"].values)
                row[f"{c}|log_loss"] = m["log_loss"]
                row[f"{c}|accuracy"] = m["accuracy"]
                row[f"{c}|auc"] = m["roc_auc"]
            else:
                m = regression_metrics(sub[c].values, sub["y"].values)
                row[f"{c}|rmse"] = m["rmse"]
                row[f"{c}|dir_acc"] = m["directional_accuracy"]
        rows.append(row)
    return pd.DataFrame(rows).set_index("group").sort_index() if rows else pd.DataFrame()


def holm_adjusted(pvals: dict[str, float]) -> dict[str, float]:
    """p-valores ajustados por Holm-Bonferroni (control del error por comparaciones múltiples)."""
    items = sorted(((k, (1.0 if v is None or np.isnan(v) else float(v))) for k, v in pvals.items()),
                   key=lambda kv: kv[1])
    m, out, running = len(items), {}, 0.0
    for i, (k, p) in enumerate(items):
        running = max(running, min(1.0, (m - i) * p))
        out[k] = running
    return out


def select_production(long: pd.DataFrame) -> dict:
    """Selección por horizonte usando SOLO la ventana de validación.

    Regla: por defecto se usa el mejor baseline (menor log loss / MSE en validación). Un modelo avanzado
    lo sustituye solo si mejora su pérdida Y la mejora es significativa (Diebold-Mariano, p < umbral).
    Así no se añade complejidad por diferencias atribuibles al azar.
    """
    vs, ve = windows()["validation"]
    max_p = float(get_config()["evaluation"].get("selection_max_dm_pvalue", 0.10))
    sel = {}
    for h in horizons():
        wc = wide(long, h, "clf", vs, ve)
        y = wc["y"].values
        ll_vec = {c: _logloss_vec(wc[c].values, y) for c in candidates(wc)}
        ref_c = best_baseline(wc, "clf")
        clf, clf_p = ref_c, np.nan
        adj_c = holm_adjusted({c: diebold_mariano(ll_vec[c], ll_vec[ref_c], h)["p_value"]
                               for c in ll_vec if not is_baseline(c)})
        for c in sorted((c for c in ll_vec if not is_baseline(c)), key=lambda c: ll_vec[c].mean()):
            if ll_vec[c].mean() < ll_vec[ref_c].mean() and adj_c[c] < max_p:
                clf, clf_p = c, adj_c[c]
                break
        wr = wide(long, h, "reg", vs, ve)
        se = {c: (wr["y"].values - wr[c].values) ** 2 for c in candidates(wr)}
        ref_r = best_baseline(wr, "reg")
        reg, reg_p = ref_r, np.nan
        adj_r = holm_adjusted({c: diebold_mariano(se[c], se[ref_r], h)["p_value"] for c in se if not is_baseline(c)})
        for c in sorted((c for c in se if not is_baseline(c)), key=lambda c: se[c].mean()):
            if se[c].mean() < se[ref_r].mean() and adj_r[c] < max_p:
                reg, reg_p = c, adj_r[c]
                break
        best_adv_c = min((c for c in ll_vec if not is_baseline(c)), key=lambda c: ll_vec[c].mean())
        best_adv_r = min((c for c in se if not is_baseline(c)), key=lambda c: se[c].mean())
        sel[h] = {"clf_candidate": clf, "clf_model": clf.split("+")[0],
                  "calibration": clf.split("+")[1] if "+" in clf else "none",
                  "clf_val_log_loss": float(ll_vec[clf].mean()), "clf_best_baseline": ref_c,
                  "clf_dm_p_vs_baseline": clf_p, "clf_best_advanced": best_adv_c,
                  "clf_best_advanced_val_log_loss": float(ll_vec[best_adv_c].mean()),
                  "reg_model": reg, "reg_val_mse": float(se[reg].mean()), "reg_best_baseline": ref_r,
                  "reg_dm_p_vs_baseline": reg_p, "reg_best_advanced": best_adv_r,
                  "clf_is_baseline": is_baseline(clf), "reg_is_baseline": is_baseline(reg),
                  "n_candidates_clf": len(adj_c), "n_candidates_reg": len(adj_r),
                  "rule": (f"mejor baseline salvo mejora significativa de un avanzado (DM p ajustado por Holm "
                           f"< {max_p} sobre todos los candidatos avanzados)")}
    return sel


def reliability(w: pd.DataFrame, cand: str) -> pd.DataFrame:
    return reliability_table(w[cand].values, w["y"].values)
