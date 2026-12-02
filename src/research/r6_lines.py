"""Ronda 6, líneas 2, 3, 5 y 6: análisis de conocimiento (no eligen candidatos de producción).

- `group_increment`  (línea 3) aportación incremental de cada grupo de variables sobre un núcleo, para dirección,
                     movimiento extremo y log-volatilidad; nula por desplazamiento circular del objetivo. Solo ventanas
                     de ajuste.
- `regime_table`     (línea 2) frecuencia observada, probabilidad media y pérdida por régimen *point-in-time*.
- `post_hoc_p1`      (H6-P1) rebote a 60 sesiones tras tendencia bajista con volatilidad alta, en ventanas que no se
                     usaron para formular la hipótesis.
- `selective_curve`  (línea 5) coste de la selección: ventaja sobre la base y acierto según la cobertura.
- `mondrian`         (línea 5) intervalos conformales del rango del 80 % globales frente a por tercil de volatilidad.
- `coherence`        (línea 6) coherencia de P(subida) entre horizontes.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.models import blocke
from src.research import r6_models as M
from src.research.r6_common import WIN, block_ci, ll_vec, window_mask
from src.utils.logging_setup import get_logger
from src.validation.splits import train_test_indices

log = get_logger(__name__)
CORE = ["log_rv_20", "dist_sma200", "mom_12_1"]
GROUPS = {
    "vol_implicita": ["vix_level", "vix_chg_5", "vix_chg_20", "vix_z_250", "vrp_20", "skew_level", "skew_chg_20",
                      "vix_rv_ratio", "vix_pct_2520", "vix_ma50_dev"],
    "vol_realizada": ["rv_5", "rv_60", "rv_250", "rv_ratio_5_60", "downside_vol_20", "vol_of_vol_60", "rv_trend_20",
                      "semivar_ratio_60", "parkinson_20", "atr_14_norm"],
    "tipos_curva": ["y3m", "y10y", "term_10y_3m", "term_30y_5y", "y10y_chg_20", "y10y_chg_60", "y3m_chg_60",
                    "fed_funds", "fed_funds_chg_126", "fed_funds_chg_252", "real_fed_funds", "inverted_frac_252",
                    "term_chg_60"],
    "credito": ["baa10y", "baa10y_chg_20", "default_spread", "default_spread_chg_126", "baa_minus_y10",
                "hyg_ief_rel_20", "hyg_ief_rel_60", "lqd_ief_rel_20"],
    "divisas_materias": ["dxy_ret_20", "dxy_ret_60", "gold_ret_20", "oil_ret_20", "oil_ret_60", "copper_gold_chg_60",
                         "copper_ret_20", "gold_spx_rel_60"],
    "macro": ["cpi_yoy", "unrate", "unrate_chg_3m", "payems_chg_3m", "indpro_yoy", "claims_yoy", "sahm_gap", "m2_yoy",
              "permits_yoy", "umcsent", "umcsent_chg_3m", "breakeven_10y"],
    "posicion_sentimiento": ["cot_nc_net_pct", "cot_nc_net_z_156w", "cot_nc_net_chg_4w", "margin_debt_yoy",
                             "margin_debt_chg_3m", "aaii_bull_bear", "aaii_bull_bear_ma8", "aaii_bull_bear_z52",
                             "liv_exp_12m", "liv_target_gap_12m", "epu_log_ma5", "epu_z_250"],
    "amplitud_indices": ["ndx_spx_rel_20", "rut_spx_rel_20", "rut_spx_rel_60", "rsp_spy_rel_20", "rsp_spy_rel_60",
                         "sector_pct_above_sma50", "sector_pct_above_sma200", "sector_dispersion_20",
                         "defensive_cyclical_20", "nya_spx_rel_20", "nya_spx_rel_60", "djt_dji_rel_20",
                         "djt_dji_rel_60", "eem_spy_rel_20", "value_growth_rel_20"],
    "valoracion": ["log_cape", "cape_pct", "earnings_yield", "excess_cape_yield", "fed_model_gap", "div_yield"],
    "calendario": ["tom_days_w{h}", "preholiday_w{h}", "novapr_frac_w{h}", "fomc_w{h}", "month",
                   "sessions_to_month_end"],
    "tecnico": ["rsi_14", "macd_hist_norm", "bb_pctb_20", "zscore_20", "up_frac_20", "up_frac_60", "streak",
                "autocorr_60", "var_ratio_5_250", "ret_skew_60"],
    "correlaciones": ["stock_bond_corr_120", "stock_tlt_corr_60", "tlt_ret_20"],
}


def _available(data, feats, P, min_cov=0.9):
    p = blocke.prot(P)
    sub = data[(data.index >= pd.Timestamp(p["train_start"])) & (data.index <= pd.Timestamp(p["tuning_end"]))]
    return [f for f in feats if f in sub and sub[f].notna().mean() >= min_cov]


def _skill_sets(data, sets: dict[str, list[str]], P, h, ycol, kind, shift=0, C=0.01) -> dict[str, float]:
    """Habilidad OOS (%) de varios conjuntos de variables frente al incondicional, en la ventana de ajuste."""
    p = blocke.prot(P)
    idx = data.index
    y = data[ycol].values.astype(float).copy()
    if shift:
        ok = np.where(~np.isnan(y))[0]
        y[ok] = np.roll(y[ok], shift)
    loss = {k: 0.0 for k in sets}
    base = 0.0
    for fold in M.folds(data, P, "tune"):
        tr, te = train_test_indices(idx, fold, h, M.emb(), p["train_start"])
        tr, te = tr[~np.isnan(y[tr])], te[~np.isnan(y[te])]
        if len(tr) < 500 or len(te) == 0:
            continue
        if kind == "clf":
            pi = np.clip(y[tr].mean(), 1e-6, 1 - 1e-6)
            base += ll_vec(np.full(len(te), pi), y[te]).sum()
        else:
            base += np.sum((y[te] - y[tr].mean()) ** 2)
        for k, feats in sets.items():
            Ztr, Zte = M._prep(data[feats].values.astype(float), tr, te)
            if kind == "clf":
                loss[k] += ll_vec(M.fit_logit(Ztr, y[tr], Zte, C), y[te]).sum()
            else:
                loss[k] += np.sum((y[te] - M.fit_ridge(Ztr, y[tr], Zte, C)) ** 2)
    return {k: 100 * (1 - v / base) for k, v in loss.items()}


def group_increment(data: pd.DataFrame, n_shifts: int = 6, block: int = 378) -> dict:
    out = {}
    for P in ("S", "L"):
        for h in M.HS:
            for tname, ycol, kind in (("up", f"up_{h}", "clf"), ("ext", f"ext_{h}", "clf"),
                                      ("logvol", f"logvol_{h}", "reg")):
                sets = {"core": _available(data, CORE, P)}
                missing = {}
                for g, feats in GROUPS.items():
                    fg = _available(data, [f.format(h=h) for f in feats], P)
                    if fg:
                        sets[g] = sets["core"] + fg
                    else:
                        missing[g] = "sin variables con cobertura ≥ 90 % en la ventana del protocolo"
                obs = _skill_sets(data, sets, P, h, ycol, kind)
                nulls = [_skill_sets(data, sets, P, h, ycol, kind, shift=k * block) for k in range(1, n_shifts + 1)]
                rec = {"core_skill": obs["core"], "groups": {}, "unavailable": missing}
                for g in sets:
                    if g == "core":
                        continue
                    d_obs = obs[g] - obs["core"]
                    d_null = np.array([nl[g] - nl["core"] for nl in nulls])
                    rec["groups"][g] = {"n_features": len(sets[g]) - len(sets["core"]), "skill": obs[g],
                                        "delta_vs_core": d_obs, "null_mean": float(d_null.mean()),
                                        "null_max": float(d_null.max()),
                                        "p_perm": float((1 + (d_null >= d_obs).sum()) / (1 + len(d_null)))}
                out[f"{P}_h{h}_{tname}"] = rec
                log.info("Grupos %s h=%d %s: núcleo %.2f %%; %s", P, h, tname, obs["core"],
                         {g: round(v["delta_vs_core"], 2) for g, v in rec["groups"].items()})
    return out


# ---------------------------------------------------------------------------------------------------------------
# Regímenes
# ---------------------------------------------------------------------------------------------------------------

def regimes(data: pd.DataFrame) -> pd.DataFrame:
    """Regímenes observables el día de la predicción (todas las columnas son variables del dataset)."""
    r = pd.DataFrame(index=data.index)
    r["vol"] = data["reg_vol_tercile"].map({0.0: "baja", 1.0: "media", 2.0: "alta"})
    r["tendencia"] = data["reg_trend_up"].map({1.0: "alcista", 0.0: "bajista"})
    r["lateral"] = np.where(data["dist_sma200"].abs() < 0.03, "lateral", "con tendencia")
    gc = data["golden_cross"]
    r["giro_tendencia"] = np.where((gc != gc.shift(20)) & gc.notna() & gc.shift(20).notna(), "giro reciente", "sin giro")
    r["ciclo"] = np.where(data["unrate_chg_3m"] > 0, "paro subiendo", "paro estable o bajando")
    r.loc[data["unrate_chg_3m"].isna(), "ciclo"] = np.nan
    r["tipos"] = np.where(data["fed_funds_chg_126"] > 0, "tipos subiendo", "tipos bajando o estables")
    r.loc[data["fed_funds_chg_126"].isna(), "tipos"] = np.nan
    r["estres"] = data["reg_stress"].map({1.0: "estrés", 0.0: "normal"})
    r["credito"] = np.where(data["default_spread_chg_126"] > 0, "diferencial ampliándose", "diferencial estrechándose")
    r.loc[data["default_spread_chg_126"].isna(), "credito"] = np.nan
    if "rsp_spy_rel_60" in data:
        r["amplitud"] = np.where(data["rsp_spy_rel_60"] < 0, "estrecha (pocas compañías)", "amplia")
        r.loc[data["rsp_spy_rel_60"].isna(), "amplitud"] = np.nan
    return r


def regime_table(pred: pd.Series, base: pd.Series, y: pd.Series, reg: pd.DataFrame, h: int) -> dict:
    """Por régimen: n, n efectivo, frecuencia observada, P media del modelo y de la base, Δ% log loss modelo-base."""
    df = pd.DataFrame({"p": pred, "b": base, "y": y}).dropna()
    out = {}
    for col in reg.columns:
        rr = reg[col].reindex(df.index)
        for v, g in df.groupby(rr):
            if len(g) < 2 * h:
                continue
            lm, lb = ll_vec(g["p"], g["y"]).mean(), ll_vec(g["b"], g["y"]).mean()
            out[f"{col}={v}"] = {"n": int(len(g)), "n_eff": int(len(g) // h), "freq_up": float(g["y"].mean()),
                                 "mean_p": float(g["p"].mean()), "mean_base": float(g["b"].mean()),
                                 "delta_pct_vs_base": float(100 * (lm / lb - 1)),
                                 "calib_gap_model": float(g["y"].mean() - g["p"].mean()),
                                 "calib_gap_base": float(g["y"].mean() - g["b"].mean())}
    return out


def post_hoc_p1(data: pd.DataFrame, h: int = 60) -> dict:
    """H6-P1: P(subida a 60) mayor tras tendencia bajista + volatilidad alta, por ventana."""
    cell = (data["reg_trend_up"] == 0) & (data["reg_vol_tercile"] == 2)
    y = data[f"up_{h}"]
    wins = {"1955-1974 (entrenamiento L)": ("1955-01-01", "1974-12-31"), "1975-1989 (ajuste L)": WIN["L_tune"],
            "1990-1999": ("1990-01-01", "1999-12-31"), "2000-2009": WIN["S_tune"],
            "2010-2020 (donde se observó)": WIN["S_decision"], "test 2021-hoy": WIN["test"]}
    out = {}
    for name, w in wins.items():
        m = window_mask(data.index, w) & y.notna().values & data["reg_trend_up"].notna().values & \
            data["reg_vol_tercile"].notna().values
        yy, cc = y[m].values, cell[m].values
        if cc.sum() < h or (~cc).sum() < h:
            out[name] = {"n_cell": int(cc.sum()), "nota": "celda con menos de h sesiones"}
            continue

        def diff(i):
            a, b = yy[i][cc[i]], yy[i][~cc[i]]
            return (a.mean() if len(a) else np.nan) - (b.mean() if len(b) else np.nan)

        ci = block_ci(lambda i: diff(i), len(yy), h, n_boot=500)
        out[name] = {"n_cell": int(cc.sum()), "n_eff_cell": int(cc.sum() // h), "freq_cell": float(yy[cc].mean()),
                     "freq_rest": float(yy[~cc].mean()), "diff": float(yy[cc].mean() - yy[~cc].mean()), "ci95": ci}
    ok = [out[k] for k in ("1955-1974 (entrenamiento L)", "1975-1989 (ajuste L)", "test 2021-hoy") if "ci95" in out[k]]
    out["confirmada"] = bool(len(ok) == 3 and all(o["ci95"][0] > 0 for o in ok))
    return out


# ---------------------------------------------------------------------------------------------------------------
# Confianza, selección y conformal
# ---------------------------------------------------------------------------------------------------------------

def selective_curve(pred: pd.Series, base: pd.Series, y: pd.Series, score: pd.Series | None = None) -> list[dict]:
    """Cobertura c: solo se emite la predicción en el c % de días con mayor `score` (por defecto |p − b|)."""
    df = pd.DataFrame({"p": pred, "b": base, "y": y}).dropna()
    s = (df["p"] - df["b"]).abs() if score is None else score.reindex(df.index)
    df = df.assign(s=s).dropna().sort_values("s", ascending=False)
    lm, lb = ll_vec(df["p"], df["y"]), ll_vec(df["b"], df["y"])
    out = []
    for c in (0.1, 0.2, 0.3, 0.5, 0.7, 1.0):
        k = max(1, int(round(c * len(df))))
        sub = df.iloc[:k]
        hit = ((sub["p"] > 0.5) == (sub["y"] > 0.5)).mean()
        base_hit = max(sub["y"].mean(), 1 - sub["y"].mean())
        out.append({"coverage": c, "n": k, "delta_pct_vs_base": float(100 * (lm[:k].mean() / lb[:k].mean() - 1)),
                    "accuracy": float(hit), "accuracy_majority_class": float(base_hit),
                    "mean_abs_dev": float(sub["s"].mean())})
    return out


def indicator_split(pred, base, y, ind, h) -> dict:
    """Ventaja del modelo sobre la base (Δ log loss) en el tercio alto frente al bajo del indicador, con IC por
    bootstrap de bloques de la diferencia."""
    df = pd.DataFrame({"p": pred, "b": base, "y": y, "i": ind}).dropna()
    q1, q2 = df["i"].quantile([1 / 3, 2 / 3])
    d = (ll_vec(df["p"], df["y"]) - ll_vec(df["b"], df["y"]))
    lo, hi = (df["i"] <= q1).values, (df["i"] >= q2).values

    def stat(i):
        return d[i][hi[i]].mean() - d[i][lo[i]].mean()

    rng = np.random.default_rng(0)
    n = len(df)
    blk = max(20, 2 * h)
    boots = []
    for _ in range(500):  # bootstrap de bloques circulares
        starts = rng.integers(0, n, n // blk + 1)
        ii = np.concatenate([(np.arange(s, s + blk) % n) for s in starts])[:n]
        boots.append(stat(ii))
    boots = np.array(boots)
    obs = stat(np.arange(n))
    # p bilateral por inversión del intervalo percentil
    p = float(min(1.0, 2 * min((boots <= 0).mean(), (boots >= 0).mean())))
    return {"n": int(n), "delta_low_tercile": float(d[lo].mean()), "delta_high_tercile": float(d[hi].mean()),
            "diff_high_minus_low": float(obs), "ci95": [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))],
            "p_value": p}


def mondrian(risk_oos: pd.DataFrame, reg_vol: pd.Series, h: int, alpha: float = 0.2, min_hist: int = 750) -> pd.DataFrame:
    """Conformal *split* walk-forward anual sobre el rango `vol_scaled`: global frente a Mondrian por tercil."""
    g = risk_oos[(risk_oos["target"] == "range") & (risk_oos["model"] == "vol_scaled") &
                 (risk_oos["horizon"] == h)].copy()
    g["date"] = pd.to_datetime(g["date"])
    g = g.set_index("date").sort_index()
    g["reg"] = reg_vol.reindex(g.index).values
    g["s"] = np.maximum(g["q_lo"] - g["y"], g["y"] - g["q_hi"])
    out = g[["q_lo", "q_hi", "y", "reg", "end_date"]].copy()
    for c in ("lo_glob", "hi_glob", "lo_mond", "hi_mond"):
        out[c] = np.nan
    for yr in sorted(set(g.index.year)):
        start = pd.Timestamp(f"{yr}-01-01")
        hist = g[(g["end_date"] < start) & g["y"].notna()]
        if len(hist) < min_hist:
            continue
        mk = out.index.year == yr
        qg = np.quantile(hist["s"], min(1.0, (1 - alpha) * (1 + 1 / len(hist))))
        out.loc[mk, "lo_glob"] = out.loc[mk, "q_lo"] - qg
        out.loc[mk, "hi_glob"] = out.loc[mk, "q_hi"] + qg
        for r in (0.0, 1.0, 2.0):
            hr = hist[hist["reg"] == r]
            q = np.quantile(hr["s"], min(1.0, (1 - alpha) * (1 + 1 / len(hr)))) if len(hr) >= 250 else qg
            mr = mk & (out["reg"] == r).values
            out.loc[mr, "lo_mond"] = out.loc[mr, "q_lo"] - q
            out.loc[mr, "hi_mond"] = out.loc[mr, "q_hi"] + q
    return out


def mondrian_summary(m: pd.DataFrame, win) -> dict:
    sub = m[window_mask(m.index, win) & m["y"].notna().values & m["lo_glob"].notna().values]
    res = {}
    for name, lo, hi in (("original", "q_lo", "q_hi"), ("global", "lo_glob", "hi_glob"), ("mondrian", "lo_mond", "hi_mond")):
        cov = ((sub["y"] >= sub[lo]) & (sub["y"] <= sub[hi]))
        width = (sub[hi] - sub[lo])
        by = {str(int(r)): {"coverage": float(cov[sub["reg"] == r].mean()), "width": float(width[sub["reg"] == r].mean()),
                            "n": int((sub["reg"] == r).sum())} for r in (0.0, 1.0, 2.0) if (sub["reg"] == r).any()}
        res[name] = {"coverage": float(cov.mean()), "width": float(width.mean()), "by_vol_tercile": by,
                     "mean_abs_coverage_error_by_tercile": float(np.mean([abs(v["coverage"] - 0.8) for v in by.values()]))}
    return res


def coherence(p5: pd.Series, p20: pd.Series, p60: pd.Series) -> dict:
    df = pd.concat({"5": p5, "20": p20, "60": p60}, axis=1).dropna()
    mono = ((df["5"] <= df["20"]) & (df["20"] <= df["60"])).mean()
    return {"n": int(len(df)), "frac_monotone": float(mono), "mean": df.mean().to_dict(),
            "corr": df.corr().round(3).to_dict()}


# ---------------------------------------------------------------------------------------------------------------
# Etapas
# ---------------------------------------------------------------------------------------------------------------

def _r14(name: str, h: int, col: str = "pred_none"):
    from src.utils.config import path
    from src.utils.io import read_parquet
    o = read_parquet(path("data_processed") / "backtest" / "oos_predictions.parquet")
    o["date"] = pd.to_datetime(o["date"])
    s = o[(o["model"] == name) & (o["horizon"] == h) & (o["task"] == "clf")].set_index("date")
    return s[col], s["y"]


def _zoo(h: int):
    from src.research.r6_common import load_r5_final, r5_series
    f = load_r5_final()
    zoo = r5_series(f, "r5_zoo", h)
    mem = f[(f["horizon"] == h) & (f["task"] == "clf") & (f["role"] == "zoo_member")]
    dis = mem.pivot_table(index="date", columns="name", values="pred").std(axis=1)
    return zoo["pred"], zoo["y"], dis


def stage_lines_tune(data: pd.DataFrame) -> dict:
    """Exploración en ventanas de ajuste (y la confirmación preregistrada de H6-P1)."""
    from src.research.r6_common import write_r6
    from src.research.r6_phase import TUNE_PARQUET
    from src.utils.io import read_parquet
    out = {"post_hoc_p1": post_hoc_p1(data)}
    reg = regimes(data)
    tune = read_parquet(TUNE_PARQUET)
    tune["date"] = pd.to_datetime(tune["date"])
    out["regimes_tune"], out["ood_tune"], out["selective_tune"], out["disagreement_tune"] = {}, {}, {}, {}
    for h in M.HS:
        for P in ("S", "L"):
            hist = M.run(data, P, h, "tune", "hist")
            name = f"r6_struct_{P}"
            c = tune[(tune["name"] == name) & (tune["horizon"] == h)].set_index("date")
            out["regimes_tune"][f"{name}_h{h}"] = regime_table(c["pred"], hist["pred"], c["y"], reg, h)
            out["selective_tune"][f"{name}_h{h}"] = selective_curve(c["pred"], hist["pred"], c["y"])
            # Frecuencia histórica por régimen: ¿dónde falla la calibración del nivel?
            out["regimes_tune"][f"hist_{P}_h{h}"] = regime_table(hist["pred"], hist["pred"], hist["y"], reg, h)
        st = M.run(data, "L", h, "tune", "logit", C=0.01)
        hist = M.run(data, "L", h, "tune", "hist")
        terc = pd.qcut(st["ood_pct"].rank(method="first"), 3, labels=False)
        tab = pd.DataFrame({"p": hist["pred"], "y": st["y"], "t": terc}).dropna()
        out["ood_tune"][f"L_h{h}"] = {
            "split": indicator_split(st["pred"], hist["pred"], st["y"], st["ood_pct"], h),
            "loss_hist_by_ood_tercile": {str(int(i)): float(ll_vec(g["p"], g["y"]).mean()) for i, g in tab.groupby("t")}}
        zp, zy, dis = _zoo(h)
        hm, _ = _r14("hist_mean", h)
        m = window_mask(zp.index, WIN["S_tune"])
        out["disagreement_tune"][f"S_h{h}"] = indicator_split(zp[m], hm.reindex(zp.index)[m], zy[m],
                                                              dis.reindex(zp.index)[m], h)
        out["selective_tune"][f"r5_zoo_h{h}"] = selective_curve(zp[m], hm.reindex(zp.index)[m], zy[m])
    write_r6(out, "lines_tune.json")
    out["groups"] = group_increment(data)
    write_r6(out, "lines_tune.json")
    return out


def stage_lines_eval(data: pd.DataFrame) -> dict:
    """Ventanas de decisión y test: indicadores de confianza (§7), conformal de Mondrian, producción por régimen,
    tablas de evidencia y coherencia entre horizontes. Nada de esto elige un modelo de producción."""
    from src.evaluation.metrics import evidence_table
    from src.research.r6_common import holm, write_r6
    from src.utils.config import path
    from src.utils.io import read_parquet
    reg = regimes(data)
    out = {"indicators": {}, "mondrian": {}, "production_regimes": {}, "evidence": {}, "selective": {}}
    for h in M.HS:
        zp, zy, dis = _zoo(h)
        hm, _ = _r14("hist_mean", h)
        st = M.run(data, "L", h, "eval", "logit", C=0.01)
        hist_l = M.run(data, "L", h, "eval", "hist")
        lg, ly = _r14("logistic", h)
        inds = {}
        for w in ("decision", "test"):
            ws = WIN["S_decision"] if w == "decision" else WIN["test"]
            wl = WIN["L_decision"] if w == "decision" else WIN["test"]
            ms = window_mask(zp.index, ws)
            ml = window_mask(st.index, wl)
            mg = window_mask(lg.index, ws)
            inds[w] = {
                "abs_dev_r5_zoo": indicator_split(zp[ms], hm.reindex(zp.index)[ms], zy[ms],
                                                  (zp - hm.reindex(zp.index)).abs()[ms], h),
                "disagreement_r5_zoo": indicator_split(zp[ms], hm.reindex(zp.index)[ms], zy[ms],
                                                       dis.reindex(zp.index)[ms], h),
                "ood_r6_struct_L": indicator_split(st["pred"][ml], hist_l["pred"][ml], st["y"][ml],
                                                   st["ood_pct"][ml], h),
                "abs_dev_logistic": indicator_split(lg[mg], hm.reindex(lg.index)[mg], ly[mg],
                                                    (lg - hm.reindex(lg.index)).abs()[mg], h),
            }
        out["indicators"][str(h)] = inds
        md = window_mask(zp.index, WIN["S_decision"])
        out["selective"][f"r5_zoo_h{h}_decision"] = selective_curve(zp[md], hm.reindex(zp.index)[md], zy[md])
        mgd = window_mask(lg.index, WIN["S_decision"])
        out["selective"][f"logistic_h{h}_decision"] = selective_curve(lg[mgd], hm.reindex(lg.index)[mgd], ly[mgd])
        # Producción por régimen (2010-2020 y test): ¿dónde está mal calibrado el nivel?
        prod_name = "logistic" if h == 20 else "hist_mean"
        prod, py = _r14(prod_name, h)
        for w in ("S_decision", "test"):
            mw = window_mask(prod.index, WIN[w])
            out["production_regimes"][f"h{h}_{w}"] = regime_table(prod[mw], hm.reindex(prod.index)[mw], py[mw], reg, h)
        # Tabla de evidencia de la producción a 20 sesiones (la única no constante).
        if h == 20:
            for w in ("S_decision", "test"):
                mw = window_mask(lg.index, WIN[w]) & ly.notna().values
                out["evidence"][f"logistic_h20_{w}"] = evidence_table(lg[mw].values, ly[mw].values, h).to_dict("records")
                vt = data["reg_vol_tercile"].reindex(lg.index).values
                for v, lab in ((0.0, "baja"), (2.0, "alta")):
                    mv = mw & (vt == v)
                    out["evidence"][f"logistic_h20_{w}_vol_{lab}"] = evidence_table(lg[mv].values, ly[mv].values,
                                                                                   h).to_dict("records")
    # Holm sobre la familia completa de indicadores de confianza (§10): 4 indicadores × 3 horizontes.
    fam = {f"{h}|{k}": v["p_value"] for h, H in out["indicators"].items() for k, v in H["decision"].items()}
    ph = holm(fam)
    for h, H in out["indicators"].items():
        for k, d in H["decision"].items():
            t = H["test"][k]
            d["p_holm"] = ph[f"{h}|{k}"]
            d["holm_family_size"] = len(fam)
            d["recommend"] = bool(d["p_holm"] < 0.10 and np.sign(d["diff_high_minus_low"]) ==
                                  np.sign(t["diff_high_minus_low"]))
    risk = read_parquet(path("data_processed") / "backtest" / "risk_oos.parquet")
    for h in M.HS:
        m = mondrian(risk, data["reg_vol_tercile"], h)
        res = {w: mondrian_summary(m, WIN[w]) for w in ("S_tune", "S_decision", "test")}
        ok = all(res[w]["mondrian"]["mean_abs_coverage_error_by_tercile"] <
                 res[w]["global"]["mean_abs_coverage_error_by_tercile"] and
                 res[w]["mondrian"]["width"] <= 1.10 * res[w]["global"]["width"] for w in ("S_decision", "test"))
        res["recommend"] = bool(ok)
        out["mondrian"][str(h)] = res
    p5, _ = _r14("hist_mean", 5)
    p20, _ = _r14("logistic", 20)
    p60, _ = _r14("hist_mean", 60)
    out["coherence_production"] = {w: coherence(p5[window_mask(p5.index, WIN[w])], p20[window_mask(p20.index, WIN[w])],
                                                p60[window_mask(p60.index, WIN[w])]) for w in ("S_decision", "test")}
    write_r6(out, "lines_eval.json")
    return out
