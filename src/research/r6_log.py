"""Ronda 6: comprobaciones *post hoc* finales y volcado de las líneas 2, 3, 5 y 6 al registro central.

`posthoc_extremes` contrasta en ventanas independientes una regularidad vista en 2010-2020 durante la evaluación de
líneas: los días en que la logística se aleja más de la frecuencia histórica. `log_lines` traduce
`lines_tune.json`, `lines_eval.json` y `posthoc_extremes.json` a filas del registro (no recalcula nada).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from src.research.r6_common import WIN, ll_vec, log_experiment, r6_path, window_mask, write_r6

MIN_P_PERM = 1 / 7  # con 6 desplazamientos nulos, el p de permutación mínimo posible


def _load(name: str) -> dict:
    return json.loads(r6_path(name).read_text(encoding="utf-8"))


def posthoc_extremes() -> dict:
    """10 % de días con mayor |p − b| de la logística (rondas 1-4) en ajuste, decisión y test.

    Se vio en 2010-2020 (`lines_eval.json`, curva selectiva). Según §8 del preregistro solo se confirmaría con el
    mismo signo en ventanas independientes: aquí 2000-2009 y el test.
    """
    from src.research.r6_lines import _r14
    out = {}
    for h in (20, 60):
        p, y = _r14("logistic", h)
        b, _ = _r14("hist_mean", h)
        df = pd.DataFrame({"p": p, "y": y, "b": b.reindex(p.index)}).dropna()
        ext = df[(df["p"] > 0.8) | (df["p"] < 0.4)]
        rec = {"extreme_days_by_year": {str(k): int(v) for k, v in ext.groupby(ext.index.year).size().items()}}
        for w in ("S_tune", "S_decision", "test"):
            d = df[window_mask(df.index, WIN[w])]
            dev = (d["p"] - d["b"]).abs()
            top = d[dev >= dev.quantile(0.9)]
            lt, lb = ll_vec(top["p"], top["y"]).mean(), ll_vec(top["b"], top["y"]).mean()
            episodes = int((top.index.to_series().diff().dt.days > 30).sum() + 1)
            rec[w] = {"n": int(len(d)), "n_top": int(len(top)), "episodes": episodes,
                      "delta_pct_vs_base": float(100 * (lt / lb - 1)), "freq_up": float(top["y"].mean()),
                      "mean_p": float(top["p"].mean()), "mean_base": float(top["b"].mean()),
                      "share_p_above_base": float((top["p"] > top["b"]).mean())}
        same = [rec[w]["delta_pct_vs_base"] < 0 for w in ("S_tune", "test")]
        rec["confirmed"] = bool(all(same))
        out[str(h)] = rec
    write_r6(out, "posthoc_extremes.json")
    return out


def mondrian_vs_production() -> dict:
    """Mondrian frente al rango que ya muestra producción (`vol_scaled` a 5 y 20 sesiones)."""
    m = _load("lines_eval.json")["mondrian"]
    out = {}
    for h, r in m.items():
        out[h] = {w: {"mondrian": r[w]["mondrian"]["mean_abs_coverage_error_by_tercile"],
                      "original": r[w]["original"]["mean_abs_coverage_error_by_tercile"],
                      "better": bool(r[w]["mondrian"]["mean_abs_coverage_error_by_tercile"] <
                                     r[w]["original"]["mean_abs_coverage_error_by_tercile"])}
                  for w in ("S_decision", "test")}
    return out


def log_lines() -> int:
    tune, ev = _load("lines_tune.json"), _load("lines_eval.json")
    n = 0
    # Línea 3: aportación incremental por grupo
    for key, v in tune["groups"].items():
        P, hs, target = key.split("_")
        for g, x in v["groups"].items():
            beats = x["p_perm"] <= MIN_P_PERM + 1e-9
            adds = beats and x["delta_vs_core"] > 0
            log_experiment(
                id=f"R6-L3-{key}-{g}", fase="ajuste", linea="3", horizonte=int(hs[1:]), objetivo=target,
                hipotesis="El grupo aporta información incremental sobre el núcleo (log_rv_20, dist_sma200, mom_12_1)",
                variables=f"núcleo + {g} ({x['n_features']} variables)", modelo="logística o Ridge L2, C = 0,01",
                entrenamiento=f"protocolo {P}", ventana_evaluacion=f"ajuste {P}",
                metrica="Δ habilidad frente al núcleo (puntos de %)", valor=x["delta_vs_core"],
                referencia="núcleo", valor_referencia=v["core_skill"], p_valor=x["p_perm"],
                decision="aporta en el ajuste (cribado)" if adds else "no aporta",
                motivo=(f"nula media {x['null_mean']:+.2f}, máx. {x['null_max']:+.2f}; p mínimo posible "
                        f"{MIN_P_PERM:.2f}" + ("; supera a la nula pero Δ < 0 (resta menos que el ruido)"
                                                if beats and not adds else "")))
            n += 1
    # Línea 2: regímenes en el ajuste (modelos estructurales)
    for key, v in tune["regimes_tune"].items():
        if key.startswith("hist"):
            continue
        name, h = key.rsplit("_h", 1)
        P = "S" if "_S" in name else "L"
        deltas = {g: round(x["delta_pct_vs_base"], 2) for g, x in v.items()}
        best = min(deltas, key=deltas.get)
        log_experiment(
            id=f"R6-L2-reg-{key}", fase="ajuste", linea="2", horizonte=int(h), objetivo="P(subida)",
            hipotesis="La ventaja del modelo frente a la frecuencia base depende del régimen point-in-time",
            modelo=name, entrenamiento=f"protocolo {P}", ventana_evaluacion=f"ajuste {P}",
            metrica="Δ log loss frente a la base por régimen (%)", valor=deltas[best], referencia="frecuencia base",
            regimenes=deltas, decision="sin régimen con ventaja estable",
            motivo=f"mejor régimen {best} ({deltas[best]:+.1f} %), con n efectivo pequeño; el modelo pierde en conjunto")
        n += 1
    for key, v in ev["production_regimes"].items():
        deltas = {g: round(x["delta_pct_vs_base"], 2) for g, x in v.items()}
        log_experiment(
            id=f"R6-L2-prod-{key}", fase="evaluación", linea="2", horizonte=int(key.split("_")[0][1:]),
            objetivo="P(subida)", hipotesis="Fiabilidad de la producción por régimen",
            modelo="producción", ventana_evaluacion=key.split("_", 1)[1], metrica="Δ log loss frente a la base (%)",
            regimenes=deltas, decision="diagnóstico", motivo="a 5 y 60 sesiones la producción es la propia base")
        n += 1
    p1 = tune["post_hoc_p1"]
    log_experiment(
        id="R6-P1", fase="ajuste", linea="2", horizonte=60, objetivo="P(subida)",
        hipotesis="H6-P1 (post hoc): P(subida a 60) es mayor tras tendencia bajista con volatilidad alta",
        modelo="frecuencia por celda", ventana_evaluacion="1955-1974, 1975-1989, 1990-1999, 2000-2009, test",
        metrica="diferencia de frecuencia (celda − resto)",
        regimenes={k: round(v["diff"], 3) for k, v in p1.items() if isinstance(v, dict)},
        decision="confirmada" if p1["confirmada"] else "no confirmada",
        motivo="el signo cambia entre décadas; en 2000-2009 es negativo con IC que excluye cero")
    n += 1
    # Línea 5: OOD, desacuerdo y abstención en el ajuste
    for key, v in tune["ood_tune"].items():
        s = v["split"]
        log_experiment(
            id=f"R6-L5-ood-{key}", fase="ajuste", linea="5", horizonte=int(key.split("_h")[1]), objetivo="P(subida)",
            hipotesis="El modelo pierde más frente a la base en los días fuera de distribución",
            modelo="r6_struct_L + percentil Mahalanobis", ventana_evaluacion="ajuste L",
            metrica="Δ pérdida tercil alto − bajo", valor=s["diff_high_minus_low"], p_valor=s["p_value"],
            decision="sin efecto significativo", motivo=f"IC95 {s['ci95'][0]:+.3f} a {s['ci95'][1]:+.3f}")
        n += 1
    for key, s in tune["disagreement_tune"].items():
        log_experiment(
            id=f"R6-L5-dis-{key}", fase="ajuste", linea="5", horizonte=int(key.split("_h")[1]), objetivo="P(subida)",
            hipotesis="El desacuerdo entre los miembros de r5_zoo señala días con peor rendimiento",
            modelo="r5_zoo", ventana_evaluacion="ajuste S", metrica="Δ pérdida tercil alto − bajo",
            valor=s["diff_high_minus_low"], p_valor=s["p_value"], decision="sin efecto significativo",
            motivo=f"IC95 {s['ci95'][0]:+.3f} a {s['ci95'][1]:+.3f}")
        n += 1
    for key, cur in tune["selective_tune"].items():
        top = cur[0]
        log_experiment(
            id=f"R6-L5-sel-tune-{key}", fase="ajuste", linea="5", horizonte=int(key.rsplit("_h", 1)[1]),
            objetivo="P(subida)", hipotesis="La ventaja crece al restringirse a los días de señal más fuerte",
            modelo=key.rsplit("_h", 1)[0], ventana_evaluacion="ajuste", metrica="Δ log loss frente a la base al 10 %",
            valor=top["delta_pct_vs_base"], regimenes={str(r["coverage"]): round(r["delta_pct_vs_base"], 2) for r in cur},
            decision="ver r6_selective_L (finalista a 60, rechazado en decisión)", motivo="curva cobertura-riesgo")
        n += 1
    # Línea 5: indicadores de confianza y Mondrian (evaluación)
    for h, H in ev["indicators"].items():
        for ind, v in H["decision"].items():
            t = H["test"][ind]
            log_experiment(
                id=f"R6-L5-ind-{ind}-h{h}", fase="evaluación", linea="5", horizonte=int(h), objetivo="P(subida)",
                hipotesis="El indicador separa días con distinta ventaja del modelo sobre la base (§7)",
                modelo=ind, ventana_evaluacion="decisión S y test", metrica="Δ pérdida tercil alto − bajo",
                valor=v["diff_high_minus_low"], referencia="test", valor_referencia=t["diff_high_minus_low"],
                p_valor=v["p_value"], p_holm=v["p_holm"],
                decision="cumple §7" if v["recommend"] else "no cumple §7",
                motivo="signo igual en test" if np.sign(v["diff_high_minus_low"]) == np.sign(t["diff_high_minus_low"])
                else "el signo cambia en test")
            n += 1
    for key, cur in ev["selective"].items():
        log_experiment(
            id=f"R6-L5-sel-eval-{key}", fase="evaluación", linea="5", horizonte=int(key.split("_h")[1].split("_")[0]),
            objetivo="P(subida)", hipotesis="Curva cobertura-riesgo de la abstención (diagnóstico, no candidato)",
            modelo=key.split("_h")[0], ventana_evaluacion="decisión S", metrica="Δ log loss frente a la base al 10 %",
            valor=cur[0]["delta_pct_vs_base"], regimenes={str(r["coverage"]): round(r["delta_pct_vs_base"], 2) for r in cur},
            decision="diagnóstico", motivo="ver R6-L5-ext (contraste post hoc)")
        n += 1
    mvp = mondrian_vs_production()
    for h, v in ev["mondrian"].items():
        d = v["S_decision"]
        log_experiment(
            id=f"R6-L5-conf-h{h}", fase="evaluación", linea="5", horizonte=int(h), objetivo="rango del 80 %",
            hipotesis="H6-L5b: el conformal de Mondrian por tercil de volatilidad mejora la cobertura condicional",
            modelo="conformal split walk-forward sobre vol_scaled", ventana_evaluacion="decisión S y test",
            metrica="error medio de cobertura por tercil", valor=d["mondrian"]["mean_abs_coverage_error_by_tercile"],
            referencia="conformal global", valor_referencia=d["global"]["mean_abs_coverage_error_by_tercile"],
            decision=("cumple §7 frente al global; no mejora a producción en decisión"
                      if v["recommend"] and not mvp[h]["S_decision"]["better"] else
                      "cumple §7" if v["recommend"] else "no cumple §7"),
            motivo=(f"rango de producción {mvp[h]['S_decision']['original']:.4f} (decisión), "
                    f"{mvp[h]['test']['original']:.4f} (test); Mondrian {mvp[h]['test']['mondrian']:.4f} en test"))
        n += 1
    ev20 = ev["evidence"]["logistic_h20_S_decision"]
    central = [r for r in ev20 if r["n"] >= 100]
    log_experiment(
        id="R6-L5-evid-h20", fase="evaluación", linea="5", horizonte=20, objetivo="P(subida)",
        hipotesis="Cuando la producción dice p, sube aproximadamente un p de las veces (por intervalo y volatilidad)",
        modelo="producción (logística)", ventana_evaluacion="decisión S y test",
        metrica="frecuencia observada por intervalo",
        regimenes={f"{r['p_low']:.2f}-{r['p_high']:.2f}": round(r["obs_freq"], 3) for r in central},
        decision="diagnóstico", motivo="la frecuencia observada no crece con la probabilidad dentro del rango central")
    n += 1
    coh = ev["coherence_production"]
    log_experiment(
        id="R6-L6-coh", fase="evaluación", linea="6", horizonte=None, objetivo="P(subida) 5/20/60",
        hipotesis="Las probabilidades de producción son coherentes entre horizontes",
        modelo="producción", ventana_evaluacion="decisión S y test", metrica="fracción de días monótonos",
        valor=coh["S_decision"]["frac_monotone"], referencia="test", valor_referencia=coh["test"]["frac_monotone"],
        decision="diagnóstico", motivo="no se impone coherencia: r6_multitask_L no pasó el ajuste")
    n += 1
    if r6_path("posthoc_extremes.json").exists():
        px = _load("posthoc_extremes.json")
        for h, v in px.items():
            log_experiment(
                id=f"R6-L5-ext-h{h}", fase="post hoc", linea="5", horizonte=int(h), objetivo="P(subida)",
                hipotesis="(post hoc) El 10 % de días con mayor |p − b| de la logística mejora a la base",
                modelo="logística (rondas 1-4)", ventana_evaluacion="2000-2009, 2010-2020 y test",
                metrica="Δ log loss frente a la base (%)", valor=v["S_decision"]["delta_pct_vs_base"],
                referencia="2000-2009 / test",
                regimenes={w: round(v[w]["delta_pct_vs_base"], 1) for w in ("S_tune", "S_decision", "test")},
                decision="confirmada" if v["confirmed"] else "no confirmada",
                motivo=f"días extremos por año {v['extreme_days_by_year']}")
            n += 1
    return n


def alt_targets_vol_only() -> dict:
    """Diagnóstico de los objetivos alternativos recomendados: ¿su habilidad es dirección o solo volatilidad?

    Se reestima cada objetivo recomendado con una única variable de volatilidad (`log_rv_20`) y la misma C, en las
    mismas ventanas. Si la versión solo-volatilidad conserva casi toda la habilidad, la información es de magnitud.
    """
    from src.research import r6_models as M
    from src.research.r6_decide import _eval_multi_ref
    dec = _load("decision.json")["alt_targets"]
    fin = _load("finalists.json")["alt_targets"]
    data = M.load_r6_data()
    spec = {"upm": ("upm_{h}", "logit", "clf"), "dnm": ("dnm_{h}", "logit", "clf"),
            "scen": ("scen_{h}", "multinomial", "multi")}
    out = {}
    for key, T in dec.items():
        P, h = key.split("_h")[0], int(key.split("_h")[1])
        for t, v in T.items():
            if not v["recommend"] or t not in spec:
                continue
            ycol, kind, lk = spec[t]
            ycol = ycol.format(h=h)
            C = fin[key][t]["C"]
            full = M.run(data, P, h, "eval", kind, ycol=ycol, C=C)
            vol = M.run(data, P, h, "eval", kind, ycol=ycol, C=C, feats=["log_rv_20"])
            ref = _eval_multi_ref(data, P, h, full) if lk == "multi" else full.assign(pred=full["base_hist"])
            rec = {}
            for w in (f"{P}_decision", "test"):
                mm = window_mask(full.index, WIN[w])
                lf, lv, lr = (M.mloss(x[mm], lk).mean() for x in (full, vol, ref))
                rec[w] = {"skill_full_pct": float(100 * (1 - lf / lr)), "skill_vol_only_pct": float(100 * (1 - lv / lr))}
            out[f"{key}_{t}"] = rec
    write_r6(out, "alt_targets_vol_only.json")
    return out


def finalist_metrics() -> dict:
    """Métricas completas (§11 de la petición) de finalistas, producción y frecuencia histórica, por ventana.

    Umbral 0,5 y umbral = frecuencia histórica de cada fecha (a 0,5 casi todo es "sube" y la accuracy coincide con
    la tasa base). La matriz de confusión es la del umbral de la frecuencia histórica.
    """
    from sklearn.metrics import confusion_matrix
    from src.evaluation.metrics import calibration_slope_intercept, classification_metrics, threshold_metrics
    from src.research.r6_decide import EVAL_PARQUET, PRODUCTION
    from src.research.r6_lines import _r14
    from src.utils.io import read_parquet
    ev = read_parquet(EVAL_PARQUET)
    ev["date"] = pd.to_datetime(ev["date"])
    out = {}
    for h in (5, 20, 60):
        hist, _ = _r14("hist_mean", h)
        prod, py = _r14(PRODUCTION[h][0].split(":")[1], h)
        series = {f"producción ({PRODUCTION[h][0]})": prod, "frecuencia histórica (r14:hist_mean)": hist}
        for name, g in ev[ev["horizon"] == h].groupby("name"):
            series[name] = g.set_index("date")["pred"]
        res = {}
        for name, s in series.items():
            for w in ("S_decision", "test"):
                df = pd.DataFrame({"p": s, "y": py, "b": hist}).dropna()
                df = df[window_mask(df.index, WIN[w])]
                if df.empty:
                    continue
                p, y = df["p"].values, df["y"].values.astype(int)
                cm = classification_metrics(p, y)
                t05 = threshold_metrics(p, y, 0.5)
                tb = threshold_metrics(p, y, df["b"].values)
                conf = confusion_matrix(y, (p > df["b"].values).astype(int), labels=[0, 1]).tolist()
                res[f"{name}|{w}"] = {
                    "n": cm["n"], "n_eff": int(cm["n"] // h), "log_loss": cm["log_loss"], "brier": cm["brier"],
                    "ece": cm["ece"], "roc_auc": cm["roc_auc"],
                    "cal_slope": calibration_slope_intercept(p, y).get("slope", np.nan),
                    "base_rate": cm["base_rate"], "mean_pred": cm["mean_pred"], "at_0.5": t05, "at_base": tb,
                    "confusion_at_base": {"tn": conf[0][0], "fp": conf[0][1], "fn": conf[1][0], "tp": conf[1][1]}}
        out[str(h)] = res
    write_r6(out, "finalist_metrics.json")
    return out
