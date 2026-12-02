"""Ronda 6: herramientas rápidas de diagnóstico (solo ventanas de AJUSTE o anteriores).

`univariate_skill`: para cada variable, logística univariante walk-forward (mismas particiones anuales, purgado
de h sesiones + embargo, ventana de entrenamiento expansiva desde el inicio del protocolo). Se ajustan TODAS las
variables a la vez con Newton vectorizado (intercepto + pendiente con una pequeña penalización L2 en la pendiente).
La referencia es el modelo de solo intercepto ajustado igual (equivale a la frecuencia histórica de cada pliegue).

Distribución nula: el mismo cálculo con el objetivo desplazado circularmente un número entero de bloques de 378
sesiones (~1,5 años). Conserva la autocorrelación de variables y objetivo y rompe su alineación temporal.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.models import blocke
from src.utils.config import get_config
from src.validation.splits import train_test_indices, yearly_folds

EPS = 1e-6


def _fit_univariate_logit(X: np.ndarray, y: np.ndarray, lam: float, iters: int = 25) -> tuple[np.ndarray, np.ndarray]:
    """Ajusta F regresiones logísticas univariantes a la vez. X: (n, F) estandarizada. Devuelve (a, b)."""
    n, F = X.shape
    p0 = np.clip(y.mean(), 1e-3, 1 - 1e-3)
    a = np.full(F, np.log(p0 / (1 - p0)))
    b = np.zeros(F)
    for _ in range(iters):
        z = a[None, :] + b[None, :] * X
        p = 1 / (1 + np.exp(-np.clip(z, -30, 30)))
        r = (y[:, None] - p)
        w = p * (1 - p)
        ga, gb = r.sum(0), (r * X).sum(0) - lam * b
        haa, hab, hbb = w.sum(0), (w * X).sum(0), (w * X * X).sum(0) + lam
        det = haa * hbb - hab ** 2
        da = (hbb * ga - hab * gb) / det
        db = (haa * gb - hab * ga) / det
        a += da
        b += db
        if np.max(np.abs(db)) < 1e-7:
            break
    return a, b


def univariate_skill(data: pd.DataFrame, feats: list[str], h: int, protocol: str, shift: int = 0,
                     lam: float = 1.0, target: str | None = None) -> pd.DataFrame:
    """Pérdida OOS (log loss) de cada variable y del intercepto en la ventana de ajuste del protocolo."""
    p = blocke.prot(protocol)
    emb = int(get_config()["validation"]["embargo_sessions"])
    sub = data[(data.index >= pd.Timestamp(p["train_start"])) & (data.index <= pd.Timestamp(p["tuning_end"]))]
    ycol = target or f"up_{h}"
    y_full = sub[ycol].values.astype(float)
    valid_y = ~np.isnan(y_full)
    if shift:
        # desplazamiento circular solo sobre las observaciones con objetivo definido
        idx = np.where(valid_y)[0]
        y_full = y_full.copy()
        y_full[idx] = np.roll(y_full[idx], shift)
    X_full = sub[feats].values.astype(float)
    folds = yearly_folds(sub.index, p["oos_start"], p["tuning_end"])
    ll_feat = np.zeros(len(feats))
    ll_int = 0.0
    n_tot = 0
    for fold in folds:
        tr, te = train_test_indices(sub.index, fold, h, emb, p["train_start"])
        tr = tr[valid_y[tr]]
        te = te[valid_y[te]]
        if len(tr) < 500 or len(te) == 0:
            continue
        Xtr, Xte = X_full[tr], X_full[te]
        med = np.nanmedian(Xtr, axis=0)
        med = np.where(np.isnan(med), 0.0, med)
        Xtr = np.where(np.isnan(Xtr), med, Xtr)
        Xte = np.where(np.isnan(Xte), med, Xte)
        mu, sd = Xtr.mean(0), Xtr.std(0)
        sd = np.where(sd < 1e-12, 1.0, sd)
        Ztr, Zte = (Xtr - mu) / sd, np.clip((Xte - mu) / sd, -10, 10)
        a, b = _fit_univariate_logit(Ztr, y_full[tr], lam)
        pz = 1 / (1 + np.exp(-(a[None, :] + b[None, :] * Zte)))
        pz = np.clip(pz, EPS, 1 - EPS)
        yt = y_full[te][:, None]
        ll_feat += (-(yt * np.log(pz) + (1 - yt) * np.log(1 - pz))).sum(0)
        pi = np.clip(y_full[tr].mean(), EPS, 1 - EPS)
        ll_int += float(-(y_full[te] * np.log(pi) + (1 - y_full[te]) * np.log(1 - pi)).sum())
        n_tot += len(te)
    return pd.DataFrame({"feature": feats, "ll": ll_feat / n_tot, "ll_intercept": ll_int / n_tot,
                         "skill_pct": 100 * (1 - (ll_feat / n_tot) / (ll_int / n_tot)), "n": n_tot})


def protocol_features(data: pd.DataFrame, h: int, protocol: str, min_cov: float = 0.9) -> list[str]:
    """Variables con al menos `min_cov` de cobertura desde el inicio del protocolo hasta el fin del ajuste."""
    p = blocke.prot(protocol)
    base = blocke.long_features(data, h) if protocol == "L" else blocke.rich_features(data, h)
    sub = data[(data.index >= pd.Timestamp(p["train_start"])) & (data.index <= pd.Timestamp(p["tuning_end"]))]
    cov = sub[base].notna().mean()
    return [f for f in base if cov[f] >= min_cov]


def univariate_null(data: pd.DataFrame, feats: list[str], h: int, protocol: str, n_shifts: int = 12,
                    block: int = 378) -> dict:
    """Habilidad observada por variable y distribución nula (por variable y del máximo entre variables)."""
    obs = univariate_skill(data, feats, h, protocol)
    nulls = []
    for k in range(1, n_shifts + 1):
        nulls.append(univariate_skill(data, feats, h, protocol, shift=k * block)["skill_pct"].values)
    N = np.vstack(nulls)  # (shifts, F)
    pooled = N.ravel()
    thr95 = float(np.quantile(pooled, 0.95))
    obs = obs.assign(null_p95_pooled=thr95,
                     p_perm=[(1 + (pooled >= s).sum()) / (1 + len(pooled)) for s in obs["skill_pct"]])
    return {"observed": obs.sort_values("skill_pct", ascending=False), "null_matrix": N,
            "null_pooled_p95": thr95, "null_max_by_shift": N.max(1).tolist(),
            "n_above_null95": int((obs["skill_pct"] > thr95).sum()), "n_features": len(feats),
            "expected_above_under_null": 0.05 * len(feats), "observed_max": float(obs["skill_pct"].max())}


def multivariate_gap(data: pd.DataFrame, feats: list[str], h: int, protocol: str, Cs=(0.001, 0.01, 0.1, 1.0)) -> dict:
    """Logística L2 con todas las variables: habilidad dentro de muestra frente a fuera de muestra (walk-forward en la
    ventana de ajuste) y estabilidad del signo de los coeficientes entre pliegues."""
    from sklearn.linear_model import LogisticRegression
    p = blocke.prot(protocol)
    emb = int(get_config()["validation"]["embargo_sessions"])
    sub = data[(data.index >= pd.Timestamp(p["train_start"])) & (data.index <= pd.Timestamp(p["tuning_end"]))]
    y = sub[f"up_{h}"].values.astype(float)
    ok = ~np.isnan(y)
    X = sub[feats].values.astype(float)
    folds = yearly_folds(sub.index, p["oos_start"], p["tuning_end"])
    res = {}
    for C in Cs:
        ins, oos, base_in, base_oos, coefs, pstd = [], [], [], [], [], []
        for fold in folds:
            tr, te = train_test_indices(sub.index, fold, h, emb, p["train_start"])
            tr, te = tr[ok[tr]], te[ok[te]]
            if len(tr) < 500 or len(te) == 0:
                continue
            med = np.nanmedian(X[tr], 0)
            med = np.where(np.isnan(med), 0.0, med)
            Xtr = np.where(np.isnan(X[tr]), med, X[tr])
            Xte = np.where(np.isnan(X[te]), med, X[te])
            mu, sd = Xtr.mean(0), Xtr.std(0)
            sd = np.where(sd < 1e-12, 1.0, sd)
            Ztr, Zte = (Xtr - mu) / sd, np.clip((Xte - mu) / sd, -10, 10)
            m = LogisticRegression(C=C, max_iter=2000).fit(Ztr, y[tr])
            pi = np.clip(y[tr].mean(), EPS, 1 - EPS)
            ptr = np.clip(m.predict_proba(Ztr)[:, 1], EPS, 1 - EPS)
            pte = np.clip(m.predict_proba(Zte)[:, 1], EPS, 1 - EPS)
            ll = lambda pp, yy: -(yy * np.log(pp) + (1 - yy) * np.log(1 - pp))
            ins.append(ll(ptr, y[tr]).mean())
            base_in.append(ll(np.full(len(tr), pi), y[tr]).mean())
            oos.append(ll(pte, y[te]).sum())
            base_oos.append(ll(np.full(len(te), pi), y[te]).sum())
            coefs.append(m.coef_[0])
            pstd.append(float(pte.std()))
        coefs = np.vstack(coefs)
        sign_agree = np.abs(np.sign(coefs).mean(0))  # 1 = mismo signo en todos los pliegues
        res[str(C)] = {"skill_in_sample_pct": float(100 * (1 - np.mean(ins) / np.mean(base_in))),
                       "skill_oos_pct": float(100 * (1 - np.sum(oos) / np.sum(base_oos))),
                       "frac_features_stable_sign_80": float((sign_agree >= 0.6).mean()),
                       "mean_pred_std_oos": float(np.mean(pstd)), "n_folds": int(len(coefs))}
    n_train_eff = int(ok.sum() // h)
    return {"by_C": res, "n_train_end_eff": n_train_eff, "n_features": len(feats)}


def overfit_bound(n_obs: int, h: int, k: int, base_rate: float) -> dict:
    """Penalización esperada por estimar k coeficientes con n_eff = n/h observaciones independientes
    (aproximación AIC: k / (2 n_eff) nats) en % de la entropía de la frecuencia base."""
    H0 = -(base_rate * np.log(base_rate) + (1 - base_rate) * np.log(1 - base_rate))
    n_eff = n_obs / h
    return {"n_eff": float(n_eff), "k": k, "entropy_base": float(H0),
            "expected_penalty_pct": float(100 * (k / (2 * n_eff)) / H0)}


def near_constant_diag(data: pd.DataFrame, horizons=(5, 20, 60), protocols=("S", "L"), n_shifts: int = 12) -> dict:
    """Auditoría C: ¿por qué los modelos complejos acaban cerca de la frecuencia histórica?"""
    from src.research.r6_common import load_r5_final, log_experiment, r5_series, window_mask, write_r6
    out = {"univariate": {}, "multivariate": {}, "overfit_bound": {}, "r5_spread": {}}
    for P in protocols:
        for h in horizons:
            feats = protocol_features(data, h, P)
            key = f"{P}_h{h}"
            log.info("Diagnóstico C %s: %d variables", key, len(feats))
            u = univariate_null(data, feats, h, P, n_shifts=n_shifts)
            obs = u["observed"]
            out["univariate"][key] = {
                "n_features": u["n_features"], "null_pooled_p95": u["null_pooled_p95"],
                "n_above_null95": u["n_above_null95"], "expected_above_under_null": u["expected_above_under_null"],
                "observed_max": u["observed_max"], "null_max_mean": float(np.mean(u["null_max_by_shift"])),
                "null_max_by_shift": u["null_max_by_shift"],
                "frac_null_max_ge_observed_max": float(np.mean(np.array(u["null_max_by_shift"]) >= u["observed_max"])),
                "median_skill": float(obs["skill_pct"].median()),
                "frac_positive_skill": float((obs["skill_pct"] > 0).mean()),
                "null_frac_positive_skill": float((u["null_matrix"] > 0).mean()),
                "top10": obs.head(10)[["feature", "skill_pct", "p_perm"]].to_dict("records")}
            out["multivariate"][key] = multivariate_gap(data, feats, h, P)
            pp = blocke.prot(P)
            sub = data[(data.index >= pd.Timestamp(pp["train_start"])) & (data.index <= pd.Timestamp(pp["tuning_end"]))]
            yv = sub[f"up_{h}"].dropna()
            out["overfit_bound"][key] = {"k_all": overfit_bound(len(yv), h, len(feats), float(yv.mean())),
                                         "k_5": overfit_bound(len(yv), h, 5, float(yv.mean()))}
    # Dispersión de las predicciones de la ronda 5 (sin calibrar) frente a la frecuencia histórica.
    final = load_r5_final()
    for h in horizons:
        rows = {}
        hm = r5_series(final, "hist_mean", h) if "hist_mean" in set(final["name"]) else None
        for n in final[(final["horizon"] == h) & (final["task"] == "clf")]["name"].unique():
            s = r5_series(final, n, h)
            m = window_mask(s.index, ("2000-01-01", "2009-12-31"))
            rows[n] = {"std_pred": float(s["pred"][m].std()), "std_pred_cal": float(s["pred_cal"][m].std()),
                       "mean_pred": float(s["pred"][m].mean())}
            if hm is not None:
                j = s["pred"][m].to_frame("a").join(hm["pred"].rename("b"), how="inner")
                rows[n]["corr_with_hist_mean"] = float(j["a"].corr(j["b"]))
        out["r5_spread"][str(h)] = rows
    write_r6(out, "diag_near_constant.json")
    for key, u in out["univariate"].items():
        mv = out["multivariate"][key]["by_C"]
        best_c = max(mv, key=lambda c: mv[c]["skill_oos_pct"])
        log_experiment(
            id=f"R6-C01-{key}", fase="auditoria", linea="C", horizonte=int(key.split("h")[1]), objetivo="P(subida)",
            hipotesis="Existen variables individuales con habilidad OOS (log loss) superior a la de la distribución nula "
                      "por desplazamiento circular del objetivo",
            variables=f"{u['n_features']} (cobertura >= 90 %)", modelo="logística univariante walk-forward",
            hiperparametros={"l2_pendiente": 1.0, "desplazamiento": 378, "n_desplazamientos": n_shifts},
            entrenamiento=f"protocolo {key.split('_')[0]}", ventana_evaluacion="ventana de ajuste del protocolo",
            metrica="nº de variables por encima del p95 nulo", valor=u["n_above_null95"],
            referencia="esperado bajo la nula", valor_referencia=u["expected_above_under_null"],
            decision="diagnóstico",
            motivo=(f"máx. observado {u['observed_max']:.2f} % frente a máx. nulo medio {u['null_max_mean']:.2f} %; "
                    f"multivariante mejor C={best_c}: dentro {mv[best_c]['skill_in_sample_pct']:.2f} % / fuera "
                    f"{mv[best_c]['skill_oos_pct']:.2f} %"))
    return out


from src.utils.logging_setup import get_logger  # noqa: E402

log = get_logger(__name__)
