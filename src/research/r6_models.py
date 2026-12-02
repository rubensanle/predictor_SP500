"""Ronda 6, fases 2-3: candidatos con muy pocos parámetros, objetivos alternativos y filtro anidado.

Todo es *walk-forward* con pliegues anuales y purgado `pos + h + 5 < inicio` (como el resto del proyecto).
- fase "tune": pliegues de la ventana de AJUSTE del protocolo (S: 2000-2009; L: 1975-1989);
- fase "eval": pliegues desde el inicio de la ventana de DECISIÓN hasta hoy (S: 2010-; L: 1990-). Solo se ejecuta
  con la configuración congelada en `finalists.json` (ver `ROUND6_PREREGISTRATION.md`).

Los datos de investigación llevan corregido el fallo de cambios de base de ALFRED (`r6_pit_fix`).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.stats import norm

from src.models import blocke
from src.research.r6_common import WIN, ll_vec
from src.utils.config import get_config
from src.utils.logging_setup import get_logger
from src.validation.splits import train_test_indices, yearly_folds

log = get_logger(__name__)
HS = (5, 20, 60)
TH_M = {5: 0.01, 20: 0.02, 60: 0.04}
TH_E = {5: 0.03, 20: 0.05, 60: 0.10}
STRUCT = {
    "S": ["log_rv_20", "vix_level", "vrp_20", "dist_sma200", "drawdown_52w", "mom_12_1", "term_10y_3m",
          "default_spread", "div_yield", "real_fed_funds"],
    "L": ["log_rv_20", "rv_250", "dist_sma200", "drawdown_52w", "mom_12_1", "term_10y_3m", "default_spread",
          "div_yield", "real_fed_funds", "indpro_yoy"],
}
CS = (0.001, 0.01, 0.1)
EMB = None


def emb() -> int:
    return int(get_config()["validation"]["embargo_sessions"])


# ---------------------------------------------------------------------------------------------------------------
# Datos
# ---------------------------------------------------------------------------------------------------------------

def load_r6_data() -> pd.DataFrame:
    from src.models.risk import add_risk_columns
    from src.research.r6_common import load_data
    from src.research.r6_pit_fix import corrected_features
    d = add_risk_columns(load_data())
    d, _ = corrected_features(d)
    d["logret_1"] = np.log(d["close"]).diff()
    for h in HS:
        r = d[f"ret_{h}"]
        ok = r.notna()
        d[f"upm_{h}"] = (r > TH_M[h]).astype(float).where(ok)
        d[f"dnm_{h}"] = (r < -TH_M[h]).astype(float).where(ok)
        d[f"ext_{h}"] = (r.abs() > TH_E[h]).astype(float).where(ok)
        d[f"scen_{h}"] = pd.Series(np.select([r < -TH_M[h], r > TH_M[h]], [0.0, 2.0], 1.0), index=d.index).where(ok)
    return d


def folds(data: pd.DataFrame, P: str, phase: str):
    p = blocke.prot(P)
    if phase == "tune":
        return yearly_folds(data.index, p["oos_start"], p["tuning_end"])
    return yearly_folds(data.index, WIN[f"{P}_decision"][0], None)


def _prep(X: np.ndarray, tr: np.ndarray, te: np.ndarray):
    Xtr, Xte = X[tr], X[te]
    med = np.nanmedian(Xtr, 0)
    med = np.where(np.isnan(med), 0.0, med)
    Xtr = np.where(np.isnan(Xtr), med, Xtr)
    Xte = np.where(np.isnan(Xte), med, Xte)
    mu, sd = Xtr.mean(0), Xtr.std(0)
    sd = np.where(sd < 1e-12, 1.0, sd)
    return (Xtr - mu) / sd, np.clip((Xte - mu) / sd, -10, 10)


def _sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


# ---------------------------------------------------------------------------------------------------------------
# Modelos por pliegue (cada uno devuelve un dict de columnas para las filas de test)
# ---------------------------------------------------------------------------------------------------------------

def fit_logit(Ztr, ytr, Zte, C):
    from sklearn.linear_model import LogisticRegression
    m = LogisticRegression(C=C, max_iter=2000).fit(Ztr, ytr.astype(int))
    return m.predict_proba(Zte)[:, 1]


def fit_multinomial(Ztr, ytr, Zte, C):
    from sklearn.linear_model import LogisticRegression
    m = LogisticRegression(C=C, max_iter=2000).fit(Ztr, ytr.astype(int))
    P = np.zeros((len(Zte), 3))
    P[:, m.classes_.astype(int)] = m.predict_proba(Zte)
    return P


def fit_ridge(Ztr, ytr, Zte, C):
    from sklearn.linear_model import Ridge
    s = ytr.std() or 1.0
    m = Ridge(alpha=1 / (2 * C)).fit(Ztr, (ytr - ytr.mean()) / s)
    return ytr.mean() + s * m.predict(Zte)


def fit_moe(Ztr, ytr, Zte, gtr, gte, C):
    """Dos expertos logísticos y puerta σ(γ0 + γ1·g). Pérdida: NLL + ½(1/C)(‖β1‖² + ‖β2‖²) + ½·γ1²."""
    k = Ztr.shape[1]
    lam = 1.0 / C
    b0 = np.zeros(k)
    pi = np.clip(ytr.mean(), 1e-3, 1 - 1e-3)
    a0 = np.log(pi / (1 - pi))

    def unpack(t):
        return t[0], t[1:k + 1], t[k + 1], t[k + 2:2 * k + 2], t[2 * k + 2], t[2 * k + 3]

    def f(t):
        a1, b1, a2, b2, g0, g1 = unpack(t)
        p1, p2 = _sig(a1 + Ztr @ b1), _sig(a2 + Ztr @ b2)
        w = _sig(g0 + g1 * gtr)
        p = np.clip(w * p1 + (1 - w) * p2, 1e-9, 1 - 1e-9)
        nll = -np.sum(ytr * np.log(p) + (1 - ytr) * np.log(1 - p))
        dp = (p - ytr) / (p * (1 - p))  # dNLL/dp
        d1 = dp * w * p1 * (1 - p1)
        d2 = dp * (1 - w) * p2 * (1 - p2)
        dw = dp * (p1 - p2) * w * (1 - w)
        grad = np.r_[d1.sum(), Ztr.T @ d1 + lam * b1, d2.sum(), Ztr.T @ d2 + lam * b2, dw.sum(), (dw * gtr).sum() + g1]
        return nll + 0.5 * lam * (b1 @ b1 + b2 @ b2) + 0.5 * g1 ** 2, grad

    t0 = np.r_[a0, b0, a0, b0, 0.0, 1.0]
    t0[1:k + 1] += 0.01
    t0[k + 2:2 * k + 2] -= 0.01
    t = minimize(f, t0, jac=True, method="L-BFGS-B").x
    a1, b1, a2, b2, g0, g1 = unpack(t)
    w = _sig(g0 + g1 * gte)
    return w * _sig(a1 + Zte @ b1) + (1 - w) * _sig(a2 + Zte @ b2)


def har_sigma(data: pd.DataFrame, tr: np.ndarray, te: np.ndarray, h: int) -> np.ndarray:
    """Volatilidad de las h sesiones siguientes (sin anualizar) por HAR ajustada en el pliegue."""
    X = data[["log_rv_5", "log_rv_20", "log_rv_60"]].values
    y = data[f"logvol_{h}"].values
    ok = ~np.isnan(y[tr]) & ~np.isnan(X[tr]).any(1)
    A = np.c_[np.ones(ok.sum()), X[tr][ok]]
    beta = np.linalg.lstsq(A, y[tr][ok], rcond=None)[0]
    Xte = X[te]
    Xte = np.where(np.isnan(Xte), np.nanmedian(X[tr], 0), Xte)
    return np.exp(np.c_[np.ones(len(te)), Xte] @ beta) * np.sqrt(h / 252)


def mahalanobis_pct(Ztr: np.ndarray, Zte: np.ndarray) -> np.ndarray:
    from sklearn.covariance import LedoitWolf
    lw = LedoitWolf().fit(Ztr)
    P = lw.precision_
    dtr = np.einsum("ij,jk,ik->i", Ztr, P, Ztr)
    dte = np.einsum("ij,jk,ik->i", Zte, P, Zte)
    srt = np.sort(dtr)
    return np.searchsorted(srt, dte) / len(srt)


# ---------------------------------------------------------------------------------------------------------------
# Motor walk-forward
# ---------------------------------------------------------------------------------------------------------------

def run(data: pd.DataFrame, P: str, h: int, phase: str, kind: str, ycol: str | None = None, C: float = 0.01,
        feats: list[str] | None = None, **kw) -> pd.DataFrame:
    """Predicciones OOS de un candidato. `kind` ∈ logit, multinomial, ridge, quantile50, moe, driftvol, hist,
    base_ewma, voladj, drift_target."""
    p = blocke.prot(P)
    feats = feats or STRUCT[P]
    ycol = ycol or f"up_{h}"
    X = data[feats].values.astype(float)
    y = data[ycol].values.astype(float) if ycol in data else None
    idx = data.index
    rows = []
    for fold in folds(data, P, phase):
        tr, te = train_test_indices(idx, fold, h, emb(), p["train_start"])
        if kind not in ("drift_target",):
            tr = tr[~np.isnan(y[tr])]
        if len(tr) < 500 or len(te) == 0:
            continue
        out = {}
        if kind in ("logit", "multinomial", "ridge", "quantile50", "moe", "voladj"):
            Ztr, Zte = _prep(X, tr, te)
            if kind == "logit":
                out["pred"] = fit_logit(Ztr, y[tr], Zte, C)
                out["ood_pct"] = mahalanobis_pct(Ztr, Zte)
            elif kind == "multinomial":
                Pm = fit_multinomial(Ztr, y[tr], Zte, C)
                for j in range(3):
                    out[f"p{j}"] = Pm[:, j]
            elif kind == "ridge":
                out["pred"] = fit_ridge(Ztr, y[tr], Zte, C)
            elif kind == "quantile50":
                from sklearn.linear_model import QuantileRegressor
                m = QuantileRegressor(quantile=0.5, alpha=1e-4, solver="highs").fit(Ztr, y[tr])
                out["pred"] = m.predict(Zte)
            elif kind == "moe":
                g = data["log_rv_20"].values
                gm, gs = np.nanmean(g[tr]), np.nanstd(g[tr])
                gtr = np.nan_to_num((g[tr] - gm) / gs)
                gte = np.nan_to_num((g[te] - gm) / gs)
                out["pred"] = fit_moe(Ztr, y[tr], Zte, gtr, gte, C)
            elif kind == "voladj":
                sig_tr = har_sigma(data, tr, tr, h)
                sig_te = har_sigma(data, tr, te, h)
                out["pred"] = sig_te * fit_ridge(Ztr, y[tr] / sig_tr, Zte, C)
                out["sigma"] = sig_te
        elif kind == "driftvol":
            lr = data["logret_1"].values
            dates_tr = idx[tr]
            m_tr = (idx >= dates_tr.min()) & (idx <= dates_tr.max())
            mu_d = np.nanmean(lr[m_tr])
            sig = har_sigma(data, tr, te, h)
            out["pred"] = norm.cdf(mu_d * h / sig)
            out["sigma"] = sig
        elif kind == "hist":
            out["pred"] = np.full(len(te), y[tr].mean())
        elif kind == "base_ewma":
            hl = kw.get("half_life_years", 10) * 252
            age = (te[0] - tr).astype(float)
            w = 0.5 ** (age / hl)
            out["pred"] = np.full(len(te), np.sum(w * y[tr]) / np.sum(w))
        elif kind == "drift_target":
            # objetivo: retorno por encima de la media de entrenamiento (umbral calculado en el pliegue)
            r = data[f"ret_{h}"].values
            trr = tr[~np.isnan(r[tr])]
            thr = r[trr].mean()
            yy = (r > thr).astype(float)
            yy[np.isnan(r)] = np.nan
            Ztr, Zte = _prep(X, trr, te)
            out["pred"] = fit_logit(Ztr, yy[trr], Zte, C)
            out["base"] = np.full(len(te), yy[trr].mean())
            out["y_fold"] = yy[te]
        df = pd.DataFrame(out, index=idx[te])
        df["fold"] = fold.label
        df["base_hist"] = y[tr].mean() if y is not None and kind != "drift_target" else df.get("base", np.nan)
        rows.append(df)
    res = pd.concat(rows)
    if y is not None:
        res["y"] = data[ycol].reindex(res.index)
    if kind == "drift_target":
        res["y"] = res.pop("y_fold")
    res["end_date"] = data[f"end_date_{h}"].reindex(res.index)
    return res


def run_multitask(data: pd.DataFrame, P: str, phase: str, C: float = 0.01, dev_mult: float = 10.0) -> dict[int, pd.DataFrame]:
    """Logística conjunta 5/20/60: intercepto por horizonte, pendientes comunes β y desviaciones δ_h penalizadas
    dev_mult veces más. Cada fila de entrenamiento respeta el purgado de su propio horizonte."""
    p = blocke.prot(P)
    feats = STRUCT[P]
    X = data[feats].values.astype(float)
    idx = data.index
    k, H = len(feats), len(HS)
    lam = 1.0 / C
    out = {h: [] for h in HS}
    for fold in folds(data, P, phase):
        trs, te = {}, None
        for h in HS:
            tr, te = train_test_indices(idx, fold, h, emb(), p["train_start"])
            y = data[f"up_{h}"].values
            trs[h] = tr[~np.isnan(y[tr])]
        if min(len(v) for v in trs.values()) < 500 or len(te) == 0:
            continue
        all_tr = np.unique(np.concatenate(list(trs.values())))
        Ztr_all, Zte = _prep(X, all_tr, te)
        pos = {v: i for i, v in enumerate(all_tr)}
        Zs = [Ztr_all[[pos[v] for v in trs[h]]] for h in HS]
        ys = [data[f"up_{h}"].values[trs[h]] for h in HS]

        def f(t):
            a = t[:H]
            beta = t[H:H + k]
            dev = t[H + k:].reshape(H, k)
            val = 0.5 * lam * beta @ beta + 0.5 * lam * dev_mult * np.sum(dev ** 2)
            g = np.zeros_like(t)
            g[H:H + k] = lam * beta
            g[H + k:] = (lam * dev_mult * dev).ravel()
            for j in range(H):
                z = a[j] + Zs[j] @ (beta + dev[j])
                q = np.clip(_sig(z), 1e-12, 1 - 1e-12)
                val -= np.sum(ys[j] * np.log(q) + (1 - ys[j]) * np.log(1 - q))
                r = q - ys[j]
                g[j] = r.sum()
                gz = Zs[j].T @ r
                g[H:H + k] += gz
                g[H + k + j * k:H + k + (j + 1) * k] += gz
            return val, g

        a0 = [np.log(np.clip(v.mean(), 1e-3, 1 - 1e-3) / (1 - np.clip(v.mean(), 1e-3, 1 - 1e-3))) for v in ys]
        t = minimize(f, np.r_[a0, np.zeros(k + H * k)], jac=True, method="L-BFGS-B").x
        beta, dev = t[H:H + k], t[H + k:].reshape(H, k)
        for j, h in enumerate(HS):
            df = pd.DataFrame({"pred": _sig(t[j] + Zte @ (beta + dev[j])), "fold": fold.label,
                               "base_hist": ys[j].mean()}, index=idx[te])
            out[h].append(df)
    res = {}
    for h in HS:
        r = pd.concat(out[h])
        r["y"] = data[f"up_{h}"].reindex(r.index)
        r["end_date"] = data[f"end_date_{h}"].reindex(r.index)
        res[h] = r
    return res


# ---------------------------------------------------------------------------------------------------------------
# Pérdidas
# ---------------------------------------------------------------------------------------------------------------

def mloss(df: pd.DataFrame, kind: str = "clf") -> np.ndarray:
    m = df["y"].notna().values
    if kind == "clf":
        return ll_vec(df["pred"].values[m], df["y"].values[m])
    if kind == "multi":
        P = np.clip(df[["p0", "p1", "p2"]].values[m], 1e-6, 1)
        yy = df["y"].values[m].astype(int)
        return -np.log(P[np.arange(len(yy)), yy])
    if kind == "reg":
        return (df["y"].values[m] - df["pred"].values[m]) ** 2
    if kind == "pinball":
        e = df["y"].values[m] - df["pred"].values[m]
        return np.maximum(0.5 * e, -0.5 * e)
    raise ValueError(kind)
