"""Ronda 6: fase de AJUSTE de los candidatos preregistrados, objetivos alternativos y congelación de finalistas.

Nada de este módulo lee las ventanas de decisión ni el test. La evaluación de decisión está en `r6_decide.py`, que
solo acepta la configuración congelada en `reports/experiments/round6/finalists.json`.
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from src.research import r6_models as M
from src.research.r6_common import (WIN, dm_test, export_tracker, ll_vec, log_experiment, r6_path, window_mask,
                                    write_r6)
from src.utils.config import path
from src.utils.io import read_parquet, write_parquet
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
TUNE_PARQUET = path("data_processed") / "backtest" / "round6_tune.parquet"


def _ext_baselines(h: int, P: str, task: str = "clf") -> dict[str, pd.Series]:
    """Baselines de rondas anteriores (predicciones OOS sin calibrar) para el protocolo."""
    out = {}
    f = read_parquet(path("data_processed") / "backtest" / "round5_final.parquet")
    f["date"] = pd.to_datetime(f["date"])
    g = f[(f["role"] == "baseline") & (f["protocol"] == P) & (f["horizon"] == h) & (f["task"] == task)]
    for n, s in g.groupby("name"):
        col = "pred_none" if "pred_none" in s and s["pred_none"].notna().any() else "pred"
        out[f"r5:{n}"] = s.set_index("date")[col]
    if P == "S":
        o = read_parquet(path("data_processed") / "backtest" / "oos_predictions.parquet")
        o["date"] = pd.to_datetime(o["date"])
        for n in (("hist_mean", "logistic") if task == "clf" else ("hist_mean", "linear")):
            s = o[(o["model"] == n) & (o["horizon"] == h) & (o["task"] == task)]
            out[f"r14:{n}"] = s.set_index("date")["pred_none" if task == "clf" else "pred"]
    return out


def _loss(df: pd.DataFrame, task="clf") -> float:
    return float(M.mloss(df, task).mean())


def _best_baseline(cand: pd.DataFrame, own_hist: pd.DataFrame, h: int, P: str, task: str = "clf") -> tuple[str, float, dict]:
    """Mejor baseline en las MISMAS fechas que el candidato (ventana de ajuste)."""
    idx = cand.index[cand["y"].notna()]
    y = cand.loc[idx, "y"].values
    lf = (lambda p: ll_vec(p, y).mean()) if task == "clf" else (lambda p: float(np.mean((y - p) ** 2)))
    res = {"hist(in-fold)": lf(own_hist["pred"].reindex(idx).values),
           "zero": lf(np.full(len(idx), 0.5 if task == "clf" else 0.0))}
    for n, s in _ext_baselines(h, P, task).items():
        v = s.reindex(idx).values
        if np.isfinite(v).all():
            res[n] = lf(v)
    best = min(res, key=res.get)
    return best, res[best], res


def tune_direction(data: pd.DataFrame) -> dict:
    """Ajuste de los candidatos de dirección y retorno; devuelve la configuración elegida y el filtro."""
    cal_choice = json.loads(r6_path("calibration_tune.json").read_text(encoding="utf-8"))["choice"]
    res, store = {}, []
    for h in M.HS:
        H = {}
        hist = {P: M.run(data, P, h, "tune", "hist") for P in ("S", "L")}
        cands = {}
        # Logística estructural (S y L) y mezcla de expertos (L), C elegido en el ajuste.
        for name, P, kind in (("r6_struct_S", "S", "logit"), ("r6_struct_L", "L", "logit"), ("r6_moe_L", "L", "moe")):
            trials = {C: M.run(data, P, h, "tune", kind, C=C) for C in M.CS}
            losses = {C: _loss(t) for C, t in trials.items()}
            C = min(losses, key=losses.get)
            cands[name] = {"P": P, "df": trials[C], "config": {"kind": kind, "C": C},
                           "trials": {str(k): v for k, v in losses.items()}}
        mt = {C: M.run_multitask(data, "L", "tune", C=C)[h] for C in M.CS}
        lmt = {C: _loss(t) for C, t in mt.items()}
        C = min(lmt, key=lmt.get)
        cands["r6_multitask_L"] = {"P": "L", "df": mt[C], "config": {"kind": "multitask", "C": C},
                                   "trials": {str(k): v for k, v in lmt.items()}}
        cands["r6_driftvol_L"] = {"P": "L", "df": M.run(data, "L", h, "tune", "driftvol"),
                                  "config": {"kind": "driftvol"}, "trials": {}}
        ew = {hl: M.run(data, "L", h, "tune", "base_ewma", half_life_years=hl) for hl in (5, 10, 20)}
        lew = {hl: _loss(t) for hl, t in ew.items()}
        hl = min(lew, key=lew.get)
        cands["r6_base_ewma_L"] = {"P": "L", "df": ew[hl], "config": {"kind": "base_ewma", "half_life_years": hl},
                                   "trials": {str(k): v for k, v in lew.items()}}
        # Recalibrados: el mejor candidato avanzado existente con la calibración elegida en B.
        cal = read_parquet(path("data_processed") / "backtest" / "round6_calibration.parquet")
        for P in ("S", "L"):
            meth = cal_choice[f"{P}_h{h}"]
            c = cal[(cal["protocol"] == P) & (cal["horizon"] == h)]
            base_names = {"r14:hist_mean", "r14:zero", "r14:logistic", "r14:linear", "r14:hist_mean_long",
                          "r5:r5_hist_mean_long", "r5:r5_logistic_long", "r5:r5_logistic_rich"}
            best, bl = None, np.inf
            for s, g in c.groupby("series"):
                if s in base_names:
                    continue
                g = g.set_index("date")
                m = window_mask(g.index, WIN[f"{P}_tune"]) & g["y"].notna().values
                if meth != "none":
                    m &= g["active"].values
                v = ll_vec(g[f"q_{meth}"].values[m], g["y"].values[m]).mean()
                if v < bl:
                    best, bl = s, v
            g = c[c["series"] == best].set_index("date")
            m = window_mask(g.index, WIN[f"{P}_tune"]) & (g["active"].values if meth != "none" else True)
            df = pd.DataFrame({"pred": g[f"q_{meth}"][m], "y": g["y"][m], "end_date": g["end_date"][m]})
            cands[f"r6_recal_{P}"] = {"P": P, "df": df, "config": {"kind": "recal", "series": best, "calibration": meth},
                                      "trials": {}}
        # Envoltorios de confianza sobre el mejor candidato L del ajuste (no recalibrado).
        lnames = ["r6_struct_L", "r6_moe_L", "r6_multitask_L", "r6_driftvol_L", "r6_base_ewma_L"]
        best_l = min(lnames, key=lambda n: _loss(cands[n]["df"]))
        base_df = cands[best_l]["df"]
        b = hist["L"]["pred"].reindex(base_df.index).values
        ood = cands["r6_struct_L"]["df"]["ood_pct"].reindex(base_df.index).values
        trials = {}
        for kappa in (0, 1, 3, 10):
            g = np.exp(-kappa * np.maximum(0, ood - 0.9) / 0.1)
            d2 = base_df.copy()
            d2["pred"] = b + (base_df["pred"].values - b) * g
            trials[kappa] = d2
        lk = {k: _loss(t) for k, t in trials.items()}
        kappa = min(lk, key=lk.get)
        cands["r6_ood_shrink_L"] = {"P": "L", "df": trials[kappa], "config": {"kind": "ood_shrink", "base": best_l,
                                                                              "kappa": kappa},
                                    "trials": {str(k): v for k, v in lk.items()}}
        dev = np.abs(base_df["pred"].values - b)
        trials, taus = {}, {}
        for q in (0, 25, 50, 75):
            tau = float(np.percentile(dev, q))
            d2 = base_df.copy()
            d2["pred"] = np.where(dev >= tau, base_df["pred"].values, b)
            trials[q], taus[q] = d2, tau
        ls = {q: _loss(t) for q, t in trials.items()}
        q = min(ls, key=ls.get)
        cands["r6_selective_L"] = {"P": "L", "df": trials[q], "config": {"kind": "selective", "base": best_l,
                                                                         "tau": taus[q], "tau_pct": q},
                                   "trials": {str(k): v for k, v in ls.items()},
                                   "coverage": float((dev >= taus[q]).mean())}
        # Calibración opcional (preregistro §3): cada finalista elige entre {sin calibrar, método elegido en B} en su
        # ventana de ajuste. B solo eligió un método distinto de 'none' para S a 60 sesiones.
        for name in ("r6_struct_S",):
            meth = cal_choice[f"S_h{h}"]
            if meth == "none":
                continue
            raw = cands[name]["df"]
            calq, active = _wf_calibrate(raw, meth, h, data)
            m = active & raw["y"].notna().values
            l_raw = ll_vec(raw["pred"].values[m], raw["y"].values[m]).mean()
            l_cal = ll_vec(calq[m], raw["y"].values[m]).mean()
            cands[name]["config"]["calibration_trial"] = {"none": float(l_raw), meth: float(l_cal)}
            if l_cal < l_raw:
                d2 = raw.copy()
                d2["pred"] = calq
                cands[name]["df"] = d2
                cands[name]["config"]["calibration"] = meth
            else:
                cands[name]["config"]["calibration"] = "none"
        for name, c in cands.items():
            bname, bloss, ball = _best_baseline(c["df"], hist[c["P"]], h, c["P"])
            loss = _loss(c["df"])
            H[name] = {"protocol": c["P"], "config": c["config"], "trials": c["trials"], "loss": loss,
                       "best_baseline": bname, "best_baseline_loss": bloss, "baselines": ball,
                       "pct_vs_best_baseline": 100 * (loss / bloss - 1),
                       "dm_vs_hist": dm_test(M.mloss(c["df"]), M.mloss(hist[c["P"]].reindex(c["df"].index).assign(
                           y=c["df"]["y"])), h),
                       "pred_std": float(c["df"]["pred"].std()), "passes_filter": bool(loss < bloss),
                       "n": int(c["df"]["y"].notna().sum())}
            if "coverage" in c:
                H[name]["coverage_directional"] = c["coverage"]
            st = c["df"][["pred", "y"]].copy()
            st["name"], st["horizon"], st["protocol"] = name, h, c["P"]
            store.append(st.reset_index().rename(columns={"index": "date"}))
        res[str(h)] = H
        log.info("h=%d: %s", h, {k: (round(v["pct_vs_best_baseline"], 2), v["passes_filter"]) for k, v in H.items()})
    write_parquet(pd.concat(store, ignore_index=True), TUNE_PARQUET)
    return res


def _wf_calibrate(df: pd.DataFrame, meth: str, h: int, data: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Calibración walk-forward anual (filas vencidas antes de cada año, mínimo 750), como en r6_calib."""
    from src.research.r6_calib import MIN_HIST, PCLIP, Cal
    q = np.clip(df["pred"].values.copy(), PCLIP, 1 - PCLIP)
    active = np.zeros(len(df), bool)
    reg = data["reg_vol_tercile"].reindex(df.index).values
    years = df.index.year
    for yr in np.unique(years):
        start = pd.Timestamp(f"{yr}-01-01")
        hist = (df["end_date"] < start).values & df["y"].notna().values
        if hist.sum() < MIN_HIST:
            continue
        mk = years == yr
        c = Cal(meth, h).fit(df["pred"].values[hist], df["y"].values[hist], reg=reg[hist])
        q[mk] = c.transform(df["pred"].values[mk], reg=reg[mk])
        active[mk] = True
    return q, active


def tune_return(data: pd.DataFrame) -> dict:
    res = {}
    for h in M.HS:
        hist = M.run(data, "L", h, "tune", "hist", ycol=f"ret_{h}")
        H = {}
        for name, kind in (("r6_ridge_struct_L", "ridge"), ("r6_voladj_L", "voladj")):
            trials = {C: M.run(data, "L", h, "tune", kind, ycol=f"ret_{h}", C=C) for C in M.CS}
            losses = {C: _loss(t, "reg") for C, t in trials.items()}
            C = min(losses, key=losses.get)
            df = trials[C]
            bname, bloss, ball = _best_baseline(df, hist, h, "L", "reg")
            loss = _loss(df, "reg")
            H[name] = {"protocol": "L", "config": {"kind": kind, "C": C}, "trials": {str(k): v for k, v in losses.items()},
                       "loss": loss, "best_baseline": bname, "best_baseline_loss": bloss, "baselines": ball,
                       "r2_oos_vs_best_baseline": 1 - loss / bloss, "passes_filter": bool(loss < bloss)}
        res[str(h)] = H
    return res


def tune_alt_targets(data: pd.DataFrame) -> dict:
    """Línea 1: ¿qué objetivos tienen información? Habilidad frente a la frecuencia/media incondicional."""
    res = {}
    for P in ("S", "L"):
        for h in M.HS:
            T = {}
            specs = [("up", f"up_{h}", "logit", "clf"), ("upm", f"upm_{h}", "logit", "clf"),
                     ("dnm", f"dnm_{h}", "logit", "clf"), ("ext", f"ext_{h}", "logit", "clf"),
                     ("crash_ref", f"crash_{h}", "logit", "clf"), ("drift", None, "drift_target", "clf"),
                     ("scen", f"scen_{h}", "multinomial", "multi"), ("ret", f"ret_{h}", "ridge", "reg"),
                     ("voladj", f"ret_{h}", "voladj", "reg"), ("q50", f"ret_{h}", "quantile50", "pinball")]
            for tname, ycol, kind, lk in specs:
                Cs = M.CS if kind != "quantile50" else (0.01,)
                trials = {}
                for C in Cs:
                    trials[C] = M.run(data, P, h, "tune", kind, ycol=ycol, C=C)
                losses = {C: float(M.mloss(t, lk).mean()) for C, t in trials.items()}
                C = min(losses, key=losses.get)
                df = trials[C]
                # Referencia incondicional en el pliegue
                if kind == "drift_target":
                    ref = df.assign(pred=df["base"])
                elif lk == "multi":
                    ref = _multi_ref(data, P, h, df)
                elif lk == "pinball":
                    ref = _median_ref(data, P, h, df)
                else:
                    ref = df.assign(pred=df["base_hist"])
                l_c, l_r = M.mloss(df, lk), M.mloss(ref, lk)
                t = dm_test(l_c, l_r, h)
                T[tname] = {"C": C, "trials": {str(k): v for k, v in losses.items()}, "loss": float(l_c.mean()),
                            "loss_ref": float(l_r.mean()), "skill_pct": -t["pct"], "dm_p": t["p"],
                            "base_rate": float(df["y"].mean()) if lk == "clf" else None,
                            "n": int(df["y"].notna().sum()), "passes_filter": bool(l_c.mean() < l_r.mean())}
            res[f"{P}_h{h}"] = T
            log.info("Objetivos %s h=%d: %s", P, h, {k: round(v["skill_pct"], 2) for k, v in T.items()})
    return res


def _multi_ref(data, P, h, df):
    from src.models import blocke
    from src.validation.splits import train_test_indices
    p = blocke.prot(P)
    y = data[f"scen_{h}"].values
    ref = df.copy()
    for fold in M.folds(data, P, "tune"):
        tr, te = train_test_indices(data.index, fold, h, M.emb(), p["train_start"])
        tr = tr[~np.isnan(y[tr])]
        freq = np.array([(y[tr] == j).mean() for j in range(3)])
        m = ref["fold"] == fold.label
        for j in range(3):
            ref.loc[m, f"p{j}"] = freq[j]
    return ref


def _median_ref(data, P, h, df):
    from src.models import blocke
    from src.validation.splits import train_test_indices
    p = blocke.prot(P)
    y = data[f"ret_{h}"].values
    ref = df.copy()
    for fold in M.folds(data, P, "tune"):
        tr, _ = train_test_indices(data.index, fold, h, M.emb(), p["train_start"])
        tr = tr[~np.isnan(y[tr])]
        ref.loc[ref["fold"] == fold.label, "pred"] = np.median(y[tr])
    return ref


def freeze_finalists(direction: dict, ret: dict, alt: dict) -> dict:
    fin = {"frozen_at_utc": pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"), "direction": {}, "return": {},
           "alt_targets": {}}
    for h, H in direction.items():
        fin["direction"][h] = {n: {"protocol": v["protocol"], "config": v["config"]} for n, v in H.items()
                               if v["passes_filter"]}
    for h, H in ret.items():
        fin["return"][h] = {n: {"protocol": v["protocol"], "config": v["config"]} for n, v in H.items()
                            if v["passes_filter"]}
    for key, T in alt.items():
        fin["alt_targets"][key] = {t: {"C": v["C"]} for t, v in T.items()
                                   if v["passes_filter"] and t not in ("up", "crash_ref", "ret")}
    blob = json.dumps(fin, sort_keys=True, ensure_ascii=False).encode("utf-8")
    fin["sha256"] = hashlib.sha256(blob).hexdigest()
    write_r6(fin, "finalists.json")
    return fin


def stage_tune() -> dict:
    data = M.load_r6_data()
    d = tune_direction(data)
    r = tune_return(data)
    a = tune_alt_targets(data)
    out = {"direction": d, "return": r, "alt_targets": a}
    write_r6(out, "tune_results.json")
    fin = freeze_finalists(d, r, a)
    for h, H in d.items():
        for n, v in H.items():
            log_experiment(
                id=f"R6-T-{n}-h{h}", fase="ajuste", linea={"r6_struct_S": "4", "r6_struct_L": "4", "r6_moe_L": "2",
                                                           "r6_multitask_L": "6", "r6_driftvol_L": "4",
                                                           "r6_base_ewma_L": "5", "r6_recal_S": "B",
                                                           "r6_recal_L": "B", "r6_ood_shrink_L": "5",
                                                           "r6_selective_L": "5"}.get(n, "-"),
                horizonte=int(h), objetivo="P(subida)", hipotesis=_HYP.get(n, ""), modelo=n,
                hiperparametros=v["config"], entrenamiento=f"protocolo {v['protocol']}",
                ventana_evaluacion=f"ajuste {v['protocol']}", metrica="log loss", valor=v["loss"],
                referencia=v["best_baseline"], valor_referencia=v["best_baseline_loss"],
                delta_pct=v["pct_vs_best_baseline"], p_valor=v["dm_vs_hist"]["p"],
                decision="finalista" if v["passes_filter"] else "descartado en el ajuste",
                motivo="mejora al mejor baseline en el ajuste" if v["passes_filter"] else
                "no mejora al mejor baseline de la ventana de ajuste")
    for key, T in a.items():
        for t, v in T.items():
            log_experiment(
                id=f"R6-L1-{t}-{key}", fase="ajuste", linea="1", horizonte=int(key.split("h")[1]), objetivo=t,
                hipotesis="El objetivo contiene información predecible con las variables estructurales",
                variables=f"STRUCT_{key[0]}", modelo="logística/Ridge/cuantil L2", hiperparametros={"C": v["C"]},
                entrenamiento=f"protocolo {key[0]}", ventana_evaluacion=f"ajuste {key[0]}",
                metrica="habilidad % frente a incondicional", valor=v["skill_pct"], p_valor=v["dm_p"],
                decision="pasa el filtro" if v["passes_filter"] else "sin habilidad en el ajuste",
                motivo=f"n={v['n']}")
    export_tracker()
    log.info("Finalistas congelados: sha256=%s", fin["sha256"])
    return out


_HYP = {
    "r6_struct_S": "10 predictores clásicos (logística L2) superan a la frecuencia histórica",
    "r6_struct_L": "10 predictores clásicos con historia larga superan a la frecuencia histórica",
    "r6_moe_L": "Dos expertos con puerta suave por volatilidad mejoran al modelo global",
    "r6_multitask_L": "Compartir pendientes entre horizontes reduce el ruido de estimación",
    "r6_driftvol_L": "P = Φ(μ̄h/σ̂): deriva constante y volatilidad prevista, sin pendientes estimadas",
    "r6_base_ewma_L": "Una frecuencia base que pondera más el pasado reciente mejora a la expansiva",
    "r6_recal_S": "El mejor candidato existente, recalibrado sin inversión, supera al baseline",
    "r6_recal_L": "El mejor candidato existente, recalibrado sin inversión, supera al baseline",
    "r6_ood_shrink_L": "Contraer hacia la base en días fuera de distribución reduce el log loss",
    "r6_selective_L": "Abstenerse (base) cuando la señal es débil reduce el log loss",
}
