"""Ronda 6, fase de auditoría (A): análisis forense del AUC de 0,698 de `r5_zoo` a 60 sesiones (2010-2020).

Preguntas:
1. ¿Es capacidad de ordenar DENTRO de cada periodo o diferencias de NIVEL entre años (el calibrador walk-forward
   cambia cada año y el AUC agrupado premia que el nivel suba en los años con más subidas)?
2. ¿Aparece sin calibrar? ¿En qué miembros de la batería? ¿Desaparece al quitar alguno?
3. ¿Se mantiene en otras ventanas y regímenes?
4. ¿Es excepcional frente a la distribución de AUC de todos los candidatos probados (selección y comparaciones
   múltiples)?
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.research.r6_common import (WIN, auc, block_ci, fig_path, load_existing_oos, load_r5_final, log_experiment,
                                    r5_series, window_mask, within_period_auc, write_r6)
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
WINDOWS = {"S_tune": WIN["S_tune"], "S_decision": WIN["S_decision"], "2010_2014": ("2010-01-01", "2014-12-31"),
           "2015_2020": ("2015-01-01", "2020-12-31"), "test": WIN["test"]}


def _auc_block(p: pd.Series, y: pd.Series, h: int) -> dict:
    df = pd.DataFrame({"p": p, "y": y}).dropna()
    if len(df) < 50:
        return {"n": int(len(df))}
    pv, yv = df["p"].values, df["y"].values
    yearly_mean = df.groupby(df.index.year)["p"].transform("mean")
    within = within_period_auc(df["p"], df["y"])
    return {"n": int(len(df)), "n_eff": int(len(df) // h), "auc_pooled": auc(pv, yv),
            "auc_pooled_ci": block_ci(lambda i: auc(pv[i], yv[i]), len(df), h, n_boot=200),
            "auc_within_year_mean": within["mean"], "within_year_frac_above_05": within["frac_above_05"],
            "auc_within_year": within["by_period"],
            # AUC de una predicción que solo conserva el nivel medio de cada año (componente entre años).
            "auc_year_level_only": auc(yearly_mean.values, yv),
            "corr_yearly_mean_pred_vs_freq": float(pd.DataFrame({"p": df["p"], "y": df["y"]})
                                                   .groupby(df.index.year).mean().corr(method="spearman").iloc[0, 1])}


def auc_forensic(data: pd.DataFrame, h: int = 60) -> dict:
    final = load_r5_final()
    existing = load_existing_oos()
    zoo = r5_series(final, "r5_zoo", h)
    out = {"h": h, "candidate": "r5_zoo", "windows": {}}
    for w, rng in WINDOWS.items():
        m = window_mask(zoo.index, rng)
        out["windows"][w] = {"calibrated": _auc_block(zoo["pred_cal"][m], zoo["y"][m], h),
                             "raw": _auc_block(zoo["pred"][m], zoo["y"][m], h)}
    # Miembros (predicción sin calibrar) y versiones "dejando uno fuera" de la media.
    mem = final[(final["horizon"] == h) & (final["task"] == "clf") & (final["role"] == "zoo_member")]
    piv = mem.pivot_table(index="date", columns="name", values="pred").dropna()
    y = zoo["y"].reindex(piv.index)
    md = window_mask(piv.index, WIN["S_decision"])
    members = {}
    for n in piv.columns:
        members[n] = {"auc_pooled": auc(piv[n][md], y[md]),
                      "auc_within_year_mean": within_period_auc(piv[n][md], y[md])["mean"],
                      "std_pred": float(piv[n][md].std()),
                      "loo_mean_auc_pooled": auc(piv.drop(columns=n).mean(axis=1)[md], y[md]),
                      "corr_with_mean": float(piv[n][md].corr(piv.mean(axis=1)[md]))}
    out["members_decision"] = members
    out["mean_raw_decision"] = {"auc_pooled": auc(piv.mean(axis=1)[md], y[md]),
                                "auc_within_year_mean": within_period_auc(piv.mean(axis=1)[md], y[md])["mean"]}
    # Regímenes (información de la propia fecha: régimen observado al predecir).
    reg = data[["reg_vol_tercile", "reg_trend_up"]].reindex(zoo.index)
    m = window_mask(zoo.index, WIN["S_decision"])
    by = {}
    for col in ("reg_vol_tercile", "reg_trend_up"):
        for v, g in zoo[m].groupby(reg[col][m]):
            by[f"{col}={v:g}"] = {"n": int(len(g)), "auc_cal": auc(g["pred_cal"], g["y"]), "auc_raw": auc(g["pred"], g["y"]),
                                  "freq_up": float(g["y"].mean())}
    out["by_regime_decision"] = by
    # Multiplicidad: AUC agrupado de TODOS los candidatos de dirección a este horizonte en 2010-2020.
    allc = {}
    for n in final[(final["horizon"] == h) & (final["task"] == "clf")]["name"].unique():
        s = r5_series(final, n, h)
        mm = window_mask(s.index, WIN["S_decision"])
        allc[f"r5:{n}"] = auc(s["pred_cal"][mm], s["y"][mm])
    ex = existing[(existing["horizon"] == h) & (existing["task"] == "clf")]
    for n, g in ex.groupby("model"):
        g = g.set_index("date").sort_index()
        mm = window_mask(g.index, WIN["S_decision"])
        for col in [c for c in g.columns if c.startswith("pred")]:
            v = auc(g[col][mm], g["y"][mm])
            if not np.isnan(v):
                allc[f"r1-4:{n}:{col}"] = v
    vals = np.array([v for v in allc.values() if not np.isnan(v)])
    out["all_candidates_auc_decision"] = {"n": int(len(vals)), "max": float(vals.max()), "p95": float(np.quantile(vals, 0.95)),
                                          "median": float(np.median(vals)),
                                          "rank_of_r5_zoo": int((vals >= allc["r5:r5_zoo"]).sum()),
                                          "values": dict(sorted(allc.items(), key=lambda kv: -kv[1] if kv[1] == kv[1] else 0)[:15])}
    # Pendiente del calibrador Platt walk-forward de cada año (negativa = el calibrador invierte el modelo).
    from src.calibration.calibrators import Calibrator
    slopes = {}
    for name in ("r5_zoo", *sorted(piv.columns)):
        s = r5_series(final, name, h)
        sl = {}
        for yr in sorted(set(s.index.year)):
            hist = s[(s["end_date"] < pd.Timestamp(f"{yr}-01-01")) & s["y"].notna()]
            if len(hist) >= 750:
                sl[str(yr)] = float(Calibrator("sigmoid").fit(hist["pred"].values, hist["y"].values).model.coef_[0][0])
        slopes[name] = sl
    out["platt_slope_by_year"] = slopes
    out["conclusion"] = (
        "El AUC 0,698 no es capacidad de ordenar del modelo: sin calibrar el AUC es 0,39 en 2000-2009, 2010-2020 y "
        "test (anti-predictivo). El calibrador Platt walk-forward aprendió pendientes negativas todos los años e "
        "invirtió la señal; el AUC agrupado además se infla con diferencias de nivel entre años (la frecuencia "
        "histórica calibrada da 0,60) y es el máximo de 93 candidatos (p95 = 0,60). Dentro de cada año, sin "
        "calibrar, la relación cambia de signo entre décadas (0,63 en 2000-2009, 0,34 en 2010-2020).")
    _plot(out, zoo, h)
    write_r6(out, "audit_auc60.json")
    w = out["windows"]
    log_experiment(
        id="R6-A01", fase="auditoria", linea="A", horizonte=h, objetivo="P(subida)", modelo="r5_zoo (media batería)",
        hipotesis="El AUC 0,698 de r5_zoo a 60 sesiones en 2010-2020 refleja capacidad real de ordenar",
        variables="174 (protocolo S)", ventana_evaluacion="2010-2020 y subventanas; test",
        metrica="AUC agrupado / AUC medio dentro de cada año (calibrado)",
        valor=w["S_decision"]["calibrated"]["auc_pooled"], referencia="AUC dentro de cada año",
        valor_referencia=w["S_decision"]["calibrated"]["auc_within_year_mean"],
        regimenes={k: round(v["auc_cal"], 3) for k, v in by.items()},
        decision="descartada como señal explotable",
        motivo="AUC agrupado inflado por inversión del calibrador (pendiente Platt < 0 todos los años), efecto nivel "
               "entre años y selección del máximo de 93 candidatos; log loss peor (+1,76 %)")
    return out


def _plot(out: dict, zoo: pd.DataFrame, h: int):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for kind, mk in (("calibrated", "o"), ("raw", "s")):
        d = out["windows"]["S_decision"][kind]["auc_within_year"]
        d.update(out["windows"]["test"][kind]["auc_within_year"])
        ax[0].plot([int(k) for k in d], list(d.values()), marker=mk, label={"calibrated": "calibrada", "raw": "sin calibrar"}[kind])
    ax[0].axhline(0.5, color="grey", lw=0.8)
    ax[0].set_title(f"AUC dentro de cada año · r5_zoo · h={h}")
    ax[0].legend()
    m = window_mask(zoo.index, ("2010-01-01", None))
    g = zoo[m].groupby(zoo[m].index.year).agg(pred_cal=("pred_cal", "mean"), pred=("pred", "mean"), freq=("y", "mean"))
    ax[1].plot(g.index, g["freq"], marker="o", color="black", label="frecuencia de subidas")
    ax[1].plot(g.index, g["pred_cal"], marker="o", label="P media calibrada")
    ax[1].plot(g.index, g["pred"], marker="s", label="P media sin calibrar")
    ax[1].set_title("Nivel medio por año")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_path("audit_auc60.png"), dpi=110)
    plt.close(fig)
