"""Ronda 6, fase 4: evaluación de los finalistas CONGELADOS con la regla preregistrada.

Comprueba la huella SHA-256 de `finalists.json` antes de calcular nada. Las predicciones de decisión y test se
generan aquí por primera vez (pliegues desde 2010 en S y desde 1990 en L).
"""
from __future__ import annotations

import hashlib
import json

import numpy as np
import pandas as pd

from src.evaluation.stats_tests import newey_west_var
from src.research import r6_models as M
from src.research.r6_common import (WIN, dm_test, export_tracker, holm, ll_vec, log_experiment, r6_path, window_mask,
                                    write_r6)
from src.research.r6_phase import _ext_baselines, _wf_calibrate
from src.utils.config import path
from src.utils.io import read_parquet, write_parquet
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
EVAL_PARQUET = path("data_processed") / "backtest" / "round6_eval.parquet"
PRODUCTION = {5: ("r14:hist_mean", "clf"), 20: ("r14:logistic", "clf"), 60: ("r14:hist_mean", "clf")}
N_PREVIOUS = {5: 45 + 9, 20: 45 + 9, 60: 45 + 9}  # candidatos de dirección evaluados en rondas 1-4 (selection.json) y 5


def load_frozen() -> dict:
    fin = json.loads(r6_path("finalists.json").read_text(encoding="utf-8"))
    sha = fin.pop("sha256")
    blob = json.dumps(fin, sort_keys=True, ensure_ascii=False).encode("utf-8")
    if hashlib.sha256(blob).hexdigest() != sha:
        raise RuntimeError("finalists.json ha cambiado desde que se congeló")
    fin["sha256"] = sha
    return fin


def _production_series(h: int) -> pd.Series:
    o = read_parquet(path("data_processed") / "backtest" / "oos_predictions.parquet")
    o["date"] = pd.to_datetime(o["date"])
    name = PRODUCTION[h][0].split(":")[1]
    s = o[(o["model"] == name) & (o["horizon"] == h) & (o["task"] == "clf")].set_index("date")
    return s["pred_none"]


def predict_finalist(data, name, spec, h, cache) -> pd.DataFrame:
    """Predicciones OOS de decisión + test de un finalista con su configuración congelada."""
    P, cfg = spec["protocol"], spec["config"]
    k = cfg["kind"]
    if k in ("logit", "moe"):
        df = M.run(data, P, h, "eval", k, C=cfg["C"])
        if cfg.get("calibration", "none") != "none":
            tune = M.run(data, P, h, "tune", k, C=cfg["C"])
            both = pd.concat([tune, df]).sort_index()
            q, _ = _wf_calibrate(both, cfg["calibration"], h, data)
            both["pred"] = q
            df = both.loc[df.index]
    elif k == "multitask":
        key = ("mt", P, cfg["C"])
        if key not in cache:
            cache[key] = M.run_multitask(data, P, "eval", C=cfg["C"])
        df = cache[key][h]
    elif k == "driftvol":
        df = M.run(data, P, h, "eval", "driftvol")
    elif k == "base_ewma":
        df = M.run(data, P, h, "eval", "base_ewma", half_life_years=cfg["half_life_years"])
    elif k == "recal":
        cal = read_parquet(path("data_processed") / "backtest" / "round6_calibration.parquet")
        g = cal[(cal["series"] == cfg["series"]) & (cal["horizon"] == h)].set_index("date")
        g = g[window_mask(g.index, (WIN[f"{P}_decision"][0], None))]
        df = pd.DataFrame({"pred": g[f"q_{cfg['calibration']}"], "y": g["y"], "end_date": g["end_date"]})
    elif k in ("ood_shrink", "selective"):
        base_spec = {"protocol": P, "config": cache["tuned"][str(h)][cfg["base"]]["config"]}
        base_df = predict_finalist(data, cfg["base"], base_spec, h, cache)
        hist = M.run(data, P, h, "eval", "hist")
        b = hist["pred"].reindex(base_df.index).values
        df = base_df.copy()
        if k == "ood_shrink":
            ood = M.run(data, P, h, "eval", "logit", C=0.01)["ood_pct"].reindex(base_df.index).values
            g = np.exp(-cfg["kappa"] * np.maximum(0, ood - 0.9) / 0.1)
            df["pred"] = b + (base_df["pred"].values - b) * g
        else:
            dev = np.abs(base_df["pred"].values - b)
            df["pred"] = np.where(dev >= cfg["tau"], base_df["pred"].values, b)
    else:
        raise ValueError(k)
    return df


def _cal_slope(p, y) -> float:
    from src.evaluation.metrics import calibration_slope_intercept
    return calibration_slope_intercept(np.asarray(p), np.asarray(y)).get("slope", np.nan)


def _mde_pct(d: np.ndarray, base_loss: float, h: int) -> float:
    """Efecto mínimo detectable (α = 0,05 bilateral, potencia 80 %) en % de la pérdida de referencia."""
    se = np.sqrt(newey_west_var(d, max(h - 1, 0)))  # newey_west_var ya es la varianza de la media
    return float(100 * 2.8 * se / base_loss)


def evaluate_direction(data: pd.DataFrame, fin: dict) -> dict:
    tuned = json.loads(r6_path("tune_results.json").read_text(encoding="utf-8"))["direction"]
    cache = {"tuned": tuned}
    out, store = {}, []
    for h_str, F in fin["direction"].items():
        h = int(h_str)
        prod = _production_series(h)
        rows = {}
        for name, spec in F.items():
            df = predict_finalist(data, name, spec, h, cache)
            P = spec["protocol"]
            hist = M.run(data, P, h, "eval", "hist")
            dwin = WIN[f"{P}_decision"]
            m = window_mask(df.index, dwin) & df["y"].notna().values
            idx = df.index[m]
            y = df.loc[idx, "y"].values
            lc = ll_vec(df.loc[idx, "pred"].values, y)
            bases = {"hist(in-fold)": hist["pred"].reindex(idx).values, "zero": np.full(len(idx), 0.5)}
            for bn, s in _ext_baselines(h, P).items():
                v = s.reindex(idx).values
                if np.isfinite(v).all():
                    bases[bn] = v
            bl = {bn: ll_vec(v, y) for bn, v in bases.items()}
            best = min(bl, key=lambda k: bl[k].mean())
            t = dm_test(lc, bl[best], h)
            # Condición 3: 2010-2020 frente a producción, mismas fechas
            m3 = window_mask(df.index, WIN["S_decision"]) & df["y"].notna().values
            i3 = df.index[m3]
            pv = prod.reindex(i3).values
            ok3 = np.isfinite(pv)
            l3c = ll_vec(df.loc[i3, "pred"].values[ok3], df.loc[i3, "y"].values[ok3]).mean()
            l3p = ll_vec(pv[ok3], df.loc[i3, "y"].values[ok3]).mean()
            rows[name] = {"protocol": P, "decision_window": dwin, "n": int(len(idx)), "n_eff": int(len(idx) // h),
                          "loss": float(lc.mean()), "best_baseline": best, "best_baseline_loss": float(bl[best].mean()),
                          "baseline_losses": {k: float(v.mean()) for k, v in bl.items()},
                          "pct_vs_best_baseline": t["pct"], "dm_p": t["p"],
                          "mde_pct": _mde_pct(lc - bl[best], float(bl[best].mean()), h),
                          "loss_2010_2020": float(l3c), "production_loss_2010_2020": float(l3p),
                          "cal_slope_decision": float(_cal_slope(df.loc[idx, "pred"].values, y)),
                          "pred_std": float(df.loc[idx, "pred"].std())}
            st = df[["pred", "y"]].copy()
            st["name"], st["horizon"], st["protocol"] = name, h, P
            store.append(st.reset_index().rename(columns={"index": "date"}))
        if not rows:
            out[h_str] = {"finalists": {}, "adopted": None, "note": "ningún candidato pasó el filtro de ajuste"}
            continue
        ph = holm({n: r["dm_p"] for n, r in rows.items()})
        m_global = N_PREVIOUS[h] + len(rows)
        for n, r in rows.items():
            r["dm_p_holm"] = ph[n]
            r["dm_p_bonferroni_global"] = float(min(1.0, r["dm_p"] * m_global))
            r["cond1"] = bool(r["loss"] < r["best_baseline_loss"])
            r["cond2"] = bool(r["dm_p_holm"] < 0.10)
            r["cond3"] = bool(r["loss_2010_2020"] <= r["production_loss_2010_2020"])
            r["cond5"] = bool(r["cal_slope_decision"] > 0)
        elig = [n for n, r in rows.items() if r["cond1"] and r["cond2"] and r["cond3"] and r["cond5"]]
        adopted, veto = None, None
        if elig:
            cand = min(elig, key=lambda n: rows[n]["loss"])
            df = [s for s in store if s["name"].iloc[0] == cand and s["horizon"].iloc[0] == h][0].set_index("date")
            mt = window_mask(df.index, WIN["test"]) & df["y"].notna().values
            it = df.index[mt]
            pv = prod.reindex(it).values
            ok = np.isfinite(pv)
            lt = ll_vec(df.loc[it, "pred"].values[ok], df.loc[it, "y"].values[ok]).mean()
            lp = ll_vec(pv[ok], df.loc[it, "y"].values[ok]).mean()
            veto = {"candidate": cand, "test_loss": float(lt), "production_test_loss": float(lp),
                    "pct": float(100 * (lt / lp - 1)), "passes": bool(lt < lp)}
            adopted = cand if veto["passes"] else None
        out[h_str] = {"finalists": rows, "eligible_1_3_5": elig, "test_veto": veto, "adopted": adopted,
                      "m_global": m_global}
        log.info("h=%d: elegibles %s · veto %s · adoptado %s", h, elig, veto, adopted)
    if store:
        write_parquet(pd.concat(store, ignore_index=True), EVAL_PARQUET)
    return out


def evaluate_return(data: pd.DataFrame, fin: dict) -> dict:
    out = {}
    for h_str, F in fin["return"].items():
        h = int(h_str)
        rows = {}
        for name, spec in F.items():
            cfg = spec["config"]
            df = M.run(data, "L", h, "eval", cfg["kind"], ycol=f"ret_{h}", C=cfg["C"])
            hist = M.run(data, "L", h, "eval", "hist", ycol=f"ret_{h}")
            m = window_mask(df.index, WIN["L_decision"]) & df["y"].notna().values
            idx = df.index[m]
            y = df.loc[idx, "y"].values
            lc = (y - df.loc[idx, "pred"].values) ** 2
            bl = {"hist(in-fold)": (y - hist["pred"].reindex(idx).values) ** 2, "zero": y ** 2}
            for bn, s in _ext_baselines(h, "L", "reg").items():
                v = s.reindex(idx).values
                if np.isfinite(v).all():
                    bl[bn] = (y - v) ** 2
            best = min(bl, key=lambda k: bl[k].mean())
            t = dm_test(lc, bl[best], h)
            mt = window_mask(df.index, WIN["test"]) & df["y"].notna().values
            it = df.index[mt]
            yt = df.loc[it, "y"].values
            r2t = 1 - np.mean((yt - df.loc[it, "pred"].values) ** 2) / np.mean((yt - hist["pred"].reindex(it).values) ** 2)
            rows[name] = {"loss": float(lc.mean()), "best_baseline": best, "r2_vs_best": 1 - lc.mean() / bl[best].mean(),
                          "dm_p": t["p"], "r2_test_vs_hist": float(r2t)}
        if rows:
            ph = holm({n: r["dm_p"] for n, r in rows.items()})
            for n, r in rows.items():
                r["dm_p_holm"] = ph[n]
                r["passes_1_2"] = bool(r["r2_vs_best"] > 0 and ph[n] < 0.10)
        out[h_str] = rows
    return out


def evaluate_alt_targets(data: pd.DataFrame, fin: dict) -> dict:
    """§7 del preregistro: objetivos alternativos que pasaron el filtro de ajuste."""
    from src.research.r6_phase import _median_ref, _multi_ref  # noqa: F401
    spec_map = {"upm": ("upm_{h}", "logit", "clf"), "dnm": ("dnm_{h}", "logit", "clf"), "ext": ("ext_{h}", "logit", "clf"),
                "drift": (None, "drift_target", "clf"), "scen": ("scen_{h}", "multinomial", "multi"),
                "voladj": ("ret_{h}", "voladj", "reg"), "q50": ("ret_{h}", "quantile50", "pinball")}
    risk = read_parquet(path("data_processed") / "backtest" / "risk_oos.parquet")
    risk["date"] = pd.to_datetime(risk["date"])
    out = {}
    for key, T in fin["alt_targets"].items():
        P, h = key.split("_h")[0], int(key.split("_h")[1])
        rows = {}
        for t, sp in T.items():
            ycol, kind, lk = spec_map[t]
            ycol = ycol.format(h=h) if ycol else None
            df = M.run(data, P, h, "eval", kind, ycol=ycol, C=sp["C"])
            if kind == "drift_target":
                ref = df.assign(pred=df["base"])
            elif lk == "multi":
                ref = _eval_multi_ref(data, P, h, df)
            elif lk == "pinball":
                ref = _eval_median_ref(data, P, h, df)
            else:
                ref = df.assign(pred=df["base_hist"])
            rec = {}
            for w in (f"{P}_decision", "test"):
                mm = window_mask(df.index, WIN[w])
                a, b = M.mloss(df[mm], lk), M.mloss(ref[mm], lk)
                tt = dm_test(a, b, h)
                rec[w] = {"skill_pct": -tt["pct"], "dm_p": tt["p"], "n": int(len(a))}
            if lk in ("clf", "multi"):
                # Redundancia (§7): correlación con P(caída fuerte) de producción. En los escenarios se usa la
                # probabilidad del escenario bajista (p0 = P(r < −m)), la componente comparable.
                crash = risk[(risk["target"] == "crash") & (risk["horizon"] == h) & (risk["model"] == "logit_vol")]
                cs = crash.set_index("date")["pred"].reindex(df.index)
                own = df["pred"] if lk == "clf" else df["p0"]
                rec["corr_with_crash_logit_vol"] = float(pd.concat([own, cs], axis=1).dropna().corr().iloc[0, 1])
            rows[t] = rec
        out[key] = rows
    # Holm por horizonte (§7 y §10 del preregistro): la familia junta los objetivos de los protocolos S y L.
    for h in M.HS:
        fam = {(key, t): r[f"{key.split('_h')[0]}_decision"]["dm_p"] for key, T in out.items()
               if int(key.split("_h")[1]) == h for t, r in T.items()}
        ph = holm({f"{k}|{t}": p for (k, t), p in fam.items()})
        for (key, t) in fam:
            r, P = out[key][t], key.split("_h")[0]
            r["dm_p_holm"] = ph[f"{key}|{t}"]
            r["holm_family_size"] = len(fam)
            red = abs(r.get("corr_with_crash_logit_vol", 0.0)) >= 0.9
            r["recommend"] = bool(r[f"{P}_decision"]["skill_pct"] > 0 and r["dm_p_holm"] < 0.10 and
                                  r["test"]["skill_pct"] > 0 and not red)
    return out


def _eval_multi_ref(data, P, h, df):
    from src.models import blocke
    from src.validation.splits import train_test_indices
    p = blocke.prot(P)
    y = data[f"scen_{h}"].values
    ref = df.copy()
    for fold in M.folds(data, P, "eval"):
        tr, _ = train_test_indices(data.index, fold, h, M.emb(), p["train_start"])
        tr = tr[~np.isnan(y[tr])]
        m = ref["fold"] == fold.label
        for j in range(3):
            ref.loc[m, f"p{j}"] = (y[tr] == j).mean()
    return ref


def _eval_median_ref(data, P, h, df):
    from src.models import blocke
    from src.validation.splits import train_test_indices
    p = blocke.prot(P)
    y = data[f"ret_{h}"].values
    ref = df.copy()
    for fold in M.folds(data, P, "eval"):
        tr, _ = train_test_indices(data.index, fold, h, M.emb(), p["train_start"])
        tr = tr[~np.isnan(y[tr])]
        ref.loc[ref["fold"] == fold.label, "pred"] = np.median(y[tr])
    return ref


def stage_decide() -> dict:
    data = M.load_r6_data()
    fin = load_frozen()
    log.info("Finalistas congelados verificados: sha256=%s", fin["sha256"])
    d = evaluate_direction(data, fin)
    r = evaluate_return(data, fin)
    a = evaluate_alt_targets(data, fin)
    out = {"sha256_finalists": fin["sha256"], "direction": d, "return": r, "alt_targets": a}
    write_r6(out, "decision.json")
    for h, H in d.items():
        for n, v in H.get("finalists", {}).items():
            veto = H.get("test_veto") or {}
            if H.get("adopted") == n:
                dec, why = "cumple la regla: se recomienda (requiere autorización)", "condiciones 1-5"
            elif veto.get("candidate") == n:
                dec, why = "no adoptado: veto de test", f"test {veto['pct']:+.2f} % frente a producción"
            else:
                failed = [c for c in ("cond1", "cond2", "cond3", "cond5") if not v[c]]
                dec, why = "no adoptado", "incumple " + ", ".join(failed)
            log_experiment(
                id=f"R6-D-{n}-h{h}", fase="decision", linea="regla", horizonte=int(h), objetivo="P(subida)",
                hipotesis="El finalista mejora al mejor baseline con significación tras Holm y no empeora producción",
                modelo=n, ventana_evaluacion=f"decisión {v['protocol']} ({v['decision_window'][0]}-{v['decision_window'][1]})",
                metrica="log loss", valor=v["loss"], referencia=v["best_baseline"],
                valor_referencia=v["best_baseline_loss"], delta_pct=v["pct_vs_best_baseline"], p_valor=v["dm_p"],
                p_holm=v["dm_p_holm"], decision=dec, motivo=why + f"; MDE {v['mde_pct']:.2f} %")
    for key, T in a.items():
        P = key.split("_h")[0]
        for t, v in T.items():
            dd = v[f"{P}_decision"]
            log_experiment(
                id=f"R6-D-alt-{t}-{key}", fase="decision", linea="1", horizonte=int(key.split("_h")[1]), objetivo=t,
                hipotesis="El objetivo alternativo mejora a su frecuencia incondicional fuera de la ventana de ajuste",
                modelo="logística/Ridge L2 STRUCT", ventana_evaluacion=f"decisión {P} y test",
                metrica="habilidad % frente a incondicional", valor=dd["skill_pct"], referencia="test",
                valor_referencia=v["test"]["skill_pct"], p_valor=dd["dm_p"], p_holm=v["dm_p_holm"],
                decision="recomendado como salida informativa" if v["recommend"] else "no recomendado",
                motivo=f"corr. con P(caída fuerte) {v.get('corr_with_crash_logit_vol', float('nan')):.2f}")
    export_tracker()
    return out
