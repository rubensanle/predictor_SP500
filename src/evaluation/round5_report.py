"""Genera docs/ROUND5_REPORT.md a partir de reports/experiments/round5_evaluation.json y
reports/reliability_summary.json. Documento GENERADO: no editar a mano."""
from __future__ import annotations

import numpy as np

from src.utils.config import PROJECT_ROOT, path
from src.utils.io import read_json

NAMES = {
    "r5_regime_rate": "Tasa base por régimen (tendencia × volatilidad)",
    "r5_voltrend": "Logística volatilidad + tendencia",
    "r5_calendar": "Calendario de la ventana futura",
    "r5_valuation": "Valoraciones (CAPE, beneficios, dividendos, curva, crédito)",
    "r5_struct": "Estructural (unión de las anteriores)",
    "r5_regime_experts": "Expertos por régimen de volatilidad",
    "r5_long_gbm": "LightGBM historia larga (Optuna)",
    "r5_zoo": "Media de la batería de 5-9 modelos (Optuna)",
    "r5_mix": "Mezcla bayesiana online de expertos",
    "zoo_enet": "Logística L1 / ElasticNet", "zoo_spline": "GAM (splines)", "zoo_rf": "Random Forest",
    "zoo_extratrees": "Extra Trees", "zoo_xgboost": "XGBoost", "zoo_lightgbm": "LightGBM", "zoo_catboost": "CatBoost",
    "zoo_mlp": "Red neuronal MLP", "zoo_gru": "GRU (secuencias de 40 días)",
}


def _f(x, d=2, pct=False, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    if pct:
        return f"{x * 100:+.{d}f} %" if sign else f"{x * 100:.{d}f} %"
    return f"{x:+.{d}f}" if sign else f"{x:.{d}f}"


def _pc(x, d=2):
    """Porcentaje ya expresado en % (p. ej. pct_delta) con signo; '—' si falta."""
    s = _f(x, d, sign=True)
    return s if s == "—" else f"{s} %"


WINDOW_LABELS = {"validation_2010_2020": "2010-2020", "test": "test (2021+)"}


def _p(x):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return "< 0.001" if x < 0.001 else f"{x:.3f}"


def build_round5_report() -> str:
    ev = read_json(path("reports") / "experiments" / "round5_evaluation.json")
    rel = read_json(path("reports") / "reliability_summary.json", {})
    if ev is None:
        raise FileNotFoundError("Falta round5_evaluation.json: ejecute --stage r5_evaluate")
    L = []
    L.append("# ROUND5_REPORT — Resultados de la ronda 5 (5, 20 y 60 sesiones)")
    L.append("")
    L.append(f"Documento generado automáticamente ({ev['generated_at_utc']}) por "
             "`python -m scripts.run_experiments --stage r5_evaluate`. No editar a mano. Plan y regla de decisión: "
             "`ROUND5_PREREGISTRATION.md`.")
    L.append("")
    L.append(f"**Regla:** {ev['rule']}.")
    L.append("")
    L.append("Δ = cambio relativo de la pérdida frente al mejor baseline de la ventana (negativo = mejor). Pérdida: log "
             "loss en dirección y MSE en retorno. p = Diebold-Mariano con varianza HAC; p Holm = ajustado entre los "
             "finalistas del horizonte.")
    for h, hres in ev["horizons"].items():
        L.append("")
        L.append(f"## Horizonte de {h} sesiones")
        for task, title in (("clf", "Dirección: P(subida)"), ("reg", "Retorno esperado")):
            t = hres[task]
            L.append("")
            L.append(f"### {title}")
            L.append("")
            L.append(f"Producción actual: `{t['production_now']}`. Seleccionado por la regla: "
                     f"**{t['selected'] or 'ninguno (se mantiene la producción)'}**.")
            L.append("")
            L.append("| Finalista | Prot. | Ventana de decisión | n indep. | Mejor baseline | Δ decisión | p | p Holm | "
                     "Δ vs producción 2010-2020 | Δ test (p) | ¿Adopta? |")
            L.append("|---|---|---|---:|---|---:|---:|---:|---:|---:|---|")
            for name, r in sorted(t["finalists"].items(), key=lambda kv: kv[1]["pct_delta"]):
                L.append(f"| {NAMES.get(name, name)} (`{name}`) | {r['protocol']} | {r['decision_window'][0][:4]}-"
                         f"{r['decision_window'][1][:4]} | {r['n_eff']} | `{r['best_baseline']}` | "
                         f"{_pc(r['pct_delta'])} | {_p(r['dm_p'])} | {_p(r['dm_p_holm'])} | "
                         f"{_pc(r['vs_production_2010_2020']['pct_delta'])} | "
                         f"{_pc(r['test']['pct_delta'])} ({_p(r['test']['dm_p'])}) | "
                         f"{'**Sí**' if r['adopt'] else 'No'} |")
            if task == "clf":
                L.append("")
                L.append("Fiabilidad de las probabilidades de cada finalista en su ventana de decisión (Brier = fiabilidad "
                         "− resolución + incertidumbre; pendiente de calibración < 1 = sobreconfianza):")
                L.append("")
                L.append("| Finalista | Calibración elegida | Log loss | Brier | Resolución | Fiabilidad | ECE [IC95] | "
                         "Pendiente | AUC [IC95] | Desv. típ. de P | Acierto / F1 / MCC (umbral tasa base) |")
                L.append("|---|---|---:|---:|---:|---:|---|---:|---|---:|---|")
                for name, r in sorted(t["finalists"].items(), key=lambda kv: kv[1]["pct_delta"]):
                    d = r["diag_decision"]
                    ab = d["at_base_rate"]
                    eci, aci = d.get("ece_ci") or [None, None], d.get("auc_ci") or [None, None]
                    L.append(f"| `{name}` | {r.get('calibration', {}).get('method', '—')} | {_f(d['log_loss'], 4)} | "
                             f"{_f(d['brier'], 4)} | {_f(d['resolution'], 4)} | {_f(d['reliability'], 4)} | "
                             f"{_f(d['ece'], 3)} [{_f(eci[0], 3)}-{_f(eci[1], 3)}] | {_f(d['slope'], 2)} | "
                             f"{_f(d['roc_auc'], 3)} [{_f(aci[0], 3)}-{_f(aci[1], 3)}] | {_f(d['pred_std'], 3)} | "
                             f"{_f(ab['accuracy'], 1, pct=True)} / {_f(ab['f1'], 2)} / {_f(ab['mcc'], 3)} |")
            g = t.get("global_holm_2010_2020", {})
            if g.get("round5"):
                L.append("")
                L.append(f"Transparencia — Holm sobre los {g['n_candidates']} candidatos de las cinco rondas en "
                         f"2010-2020 (referencia `{g['reference']}`): " + "; ".join(
                             f"`{k}` Δ {_pc(v['pct_delta'])}, p Holm global {_p(v['p_holm_global'])}"
                             for k, v in sorted(g["round5"].items(), key=lambda kv: kv[1]["pct_delta"])[:4]) + ".")
        zm = hres.get("zoo_members", {})
        if zm:
            L.append("")
            L.append("### Todos los candidatos en la ventana común (diagnóstico frente a la frecuencia/media histórica)")
            L.append("")
            L.append("Dirección: Δ log loss con la calibración elegida en la ventana de ajuste y, entre paréntesis, sin "
                     "calibrar. Retorno: Δ MSE.")
            L.append("")
            L.append("| Modelo | Calibración | Dirección Δ 2010-2020 | AUC 2010-2020 | Dirección Δ test | AUC test | "
                     "Retorno Δ 2010-2020 | Retorno Δ test |")
            L.append("|---|---|---:|---:|---:|---:|---:|---:|")
            names = sorted(set(zm.get("clf", {})) | set(zm.get("reg", {})),
                           key=lambda n: zm.get("clf", {}).get(n, {}).get("pct_vs_hist_2010_2020", 99))
            for n in names:
                c, r = zm.get("clf", {}).get(n, {}), zm.get("reg", {}).get(n, {})
                L.append(f"| {NAMES.get(n, n)} | {c.get('calibration') or '—'} | "
                         f"{_pc(c.get('pct_vs_hist_2010_2020'))} "
                         f"({_pc(c.get('raw_pct_vs_hist_2010_2020'))}) | "
                         f"{_f(c.get('auc_2010_2020'), 3)} | {_pc(c.get('pct_vs_hist_test'))} "
                         f"({_pc(c.get('raw_pct_vs_hist_test'))}) | "
                         f"{_f(c.get('auc_test'), 3)} | {_pc(r.get('pct_vs_hist_2010_2020'))} | "
                         f"{_pc(r.get('pct_vs_hist_test'))} |")
        eb = hres.get("enriched_baselines", {})
        if eb:
            L.append("")
            L.append("Baselines lineales con todas las variables de su protocolo frente a la frecuencia/media histórica "
                     "(informativo, no elegibles): " + "; ".join(
                         f"{task} `{n}` decisión {_pc(v['decision']['pct_vs_hist'])} "
                         f"(p {_p(v['decision']['dm_p'])}), test {_pc(v['test']['pct_vs_hist'])}"
                         for task, d in eb.items() for n, v in d.items()) + ".")
    mix = ev.get("calibration_mix", {}).get("mix", {})
    if mix:
        L.append("")
        L.append("## Mezcla online: pesos medios en 2010-2020")
        L.append("")
        for k, m in mix.items():
            top = sorted(m["mean_weights_decision"].items(), key=lambda kv: -kv[1])[:5]
            L.append(f"- `{k}` (η·h = {m['eta_h']}, vida media {m['half_life'] or '∞'}): " +
                     ", ".join(f"{a} {b:.2f}" for a, b in top))
    if rel:
        L.append("")
        L.append("## Fiabilidad de la probabilidad publicada (producción)")
        L.append("")
        L.append("Calibración por régimen en 2010-2020 y en el test (IC 95 % con tamaño efectivo n/h):")
        L.append("")
        L.append("| h | Ventana | Régimen | Prob. media | Subió | IC 95 % | ¿Dentro? |")
        L.append("|---:|---|---|---:|---:|---|---|")
        for h, hs in rel.get("horizons", {}).items():
            for w in ("validation_2010_2020", "test"):
                for row in hs.get(w, {}).get("by_vol_regime", []) + hs.get(w, {}).get("by_trend", []):
                    L.append(f"| {h} | {WINDOW_LABELS.get(w, w)} | {row['regime']} | {_f(row['mean_pred'], 1, pct=True)} | "
                             f"{_f(row['obs_freq'], 1, pct=True)} | {_f(row['ci_low'], 0, pct=True)}-"
                             f"{_f(row['ci_high'], 0, pct=True)} | {'sí' if row['pred_inside_ci'] else '**no**'} |")
        aci = rel.get("range_aci", {})
        if aci:
            L.append("")
            L.append("Rango del 80 %: cobertura del rango condicionado a la volatilidad, sin y con conformal adaptativo "
                     "por régimen (ACI, γ elegido en 2000-2009):")
            L.append("")
            L.append("| h | Ventana | Cobertura (sin → con ACI) | Peor régimen: desviación de 80 % (sin → con) | "
                     "Pinball (sin → con) |")
            L.append("|---:|---|---|---|---|")
            for h, a in aci.items():
                for w in ("validation_2010_2020", "test"):
                    b, c = a[w]["vol_scaled"], a[w]["vol_scaled_aci"]
                    L.append(f"| {h} | {WINDOW_LABELS.get(w, w)} | {_f(b['coverage'], 1, pct=True)} → "
                             f"{_f(c['coverage'], 1, pct=True)} | {_f(b['max_regime_gap'], 1, pct=True)} → "
                             f"{_f(c['max_regime_gap'], 1, pct=True)} | {_f(b['pinball'] * 1e3, 3)} → "
                             f"{_f(c['pinball'] * 1e3, 3)} (×10⁻³) |")
    text = "\n".join(L) + "\n"
    (PROJECT_ROOT / "docs" / "ROUND5_REPORT.md").write_text(text, encoding="utf-8")
    return text
