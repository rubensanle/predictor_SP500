"""Generación de informes a partir de resultados reales del backtest.

Produce:
  docs/BASELINE_REPORT.md, docs/MODEL_COMPARISON_REPORT.md, docs/VALIDATION_REPORT.md
  reports/metrics_summary.json (consumido por la aplicación web)
  models/selection.json        (modelo elegido por horizonte, solo con la ventana de validación)
  reports/figures/*.png
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.evaluation import compare as cmp  # noqa: E402
from src.evaluation.metrics import classification_metrics  # noqa: E402
from src.evaluation.stats_tests import diebold_mariano  # noqa: E402
from src.utils.config import PROJECT_ROOT, get_config, horizons, path  # noqa: E402
from src.utils.io import read_json, read_parquet, utc_now_str, write_json  # noqa: E402
from src.utils.logging_setup import get_logger  # noqa: E402

log = get_logger(__name__)
DOCS = PROJECT_ROOT / "docs"
H_LABEL = {1: "1 sesión", 5: "5 sesiones", 20: "20 sesiones", 60: "60 sesiones"}


def _f(x, nd=4, pct=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    if isinstance(x, tuple):
        return "[" + ", ".join(_f(v, nd, pct) for v in x) + "]"
    return f"{x:.{nd - 2}%}" if pct else f"{x:.{nd}f}"


def _md_table(df: pd.DataFrame, cols: list[tuple[str, str, dict]]) -> list[str]:
    head = "| Candidato | " + " | ".join(c[1] for c in cols) + " |"
    sep = "|---|" + "|".join("---:" for _ in cols) + "|"
    lines = [head, sep]
    for idx, row in df.iterrows():
        cells = [_f(row.get(c[0]), **c[2]) if not isinstance(row.get(c[0]), str) else row.get(c[0]) for c in cols]
        lines.append(f"| {idx} | " + " | ".join(cells) + " |")
    return lines


CLF_COLS = [("n", "N", {"nd": 0}), ("accuracy", "Acierto direccional", {"pct": True}), ("roc_auc", "ROC-AUC", {}),
            ("brier", "Brier", {}), ("log_loss", "Log loss", {}), ("precision", "Precisión", {}),
            ("recall", "Recall", {}), ("ece", "ECE", {}), ("d_log_loss", "Δ log loss vs ref", {}),
            ("pct_d_log_loss", "Δ% log loss", {"nd": 2}), ("dm_p_log_loss", "p DM (log loss)", {"nd": 3}),
            ("d_accuracy", "Δ acierto", {"pct": True}), ("auc_ci", "IC95% AUC", {"nd": 3}),
            ("auc_diff_ci", "IC95% ΔAUC", {"nd": 3})]
REG_COLS = [("n", "N", {"nd": 0}), ("mae", "MAE", {"nd": 5}), ("rmse", "RMSE", {"nd": 5}),
            ("r2_oos_vs_zero", "R² OOS vs 0", {}), ("r2_oos_vs_hist_mean", "R² OOS vs media", {}),
            ("directional_accuracy", "Acierto de signo", {"pct": True}), ("pct_d_mse", "Δ% MSE vs ref", {"nd": 2}),
            ("dm_p_mse", "p DM (MSE)", {"nd": 3}), ("cw_p_vs_hist_mean", "p Clark-West", {"nd": 3})]


def _verdict_clf(row_val: pd.Series, row_test: pd.Series) -> str:
    """Veredicto de mejora de un candidato frente a la referencia (validación y test)."""
    def one(r):
        if r["d_log_loss"] < 0 and r["dm_p_log_loss"] < 0.05:
            return "mejora significativa"
        if r["d_log_loss"] < 0:
            return "mejora no significativa"
        return "no mejora"
    return f"validación: {one(row_val)}; test: {one(row_test)}"


def _plot_reliability(rel_val: pd.DataFrame, rel_test: pd.DataFrame, title: str, out) -> None:
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.plot([0, 1], [0, 1], ls="--", color="#888", lw=1, label="Calibración perfecta")
    for rel, lab, col in ((rel_val, "Validación 2010-2020", "#2a6f97"), (rel_test, "Test 2021-hoy", "#e07a1f")):
        r = rel[rel["n"] >= 15]
        ax.plot(r["mean_pred"], r["obs_freq"], marker="o", color=col, label=lab)
    ax.set_xlabel("Probabilidad de subida predicha")
    ax.set_ylabel("Frecuencia observada de subidas")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_title(title, fontsize=10)
    ax.legend(fontsize=8, loc="upper left")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)


def _plot_by_year(by_year: pd.DataFrame, cands: list[str], title: str, out, metric="log_loss") -> None:
    fig, ax = plt.subplots(figsize=(8, 3.5))
    for c in cands:
        col = f"{c}|{metric}"
        if col in by_year:
            ax.plot(by_year.index.astype(str), by_year[col], marker="o", ms=3, label=c)
    ax.set_title(title, fontsize=10)
    ax.set_ylabel(metric)
    ax.tick_params(axis="x", rotation=90, labelsize=7)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)


def _buy_and_hold_annex(long: pd.DataFrame, sel: dict) -> list[str]:
    """Anexo informativo (h=1): exposición 100% si P(subida)>0.5, 0% si no, frente a comprar y mantener.

    NO es una recomendación de inversión. Coste: 5 pb por cambio de posición. Sin intereses de la liquidez.
    """
    c = sel[1]["clf_candidate"]
    lines = ["", "## Anexo A. Referencia de inversión (Buy & Hold) — solo informativo", "",
             "Ejercicio ilustrativo para h = 1 sesión: estar invertido al día siguiente solo si P(subida) > 50 % "
             f"según `{c}`, con un coste de 5 pb por cambio de posición. No es una recomendación ni una estrategia "
             "propuesta; el acierto direccional no implica rentabilidad.", "",
             "| Ventana | Estrategia | Rent. anualizada | Volatilidad | Sharpe (sin tipo libre) | Máx. drawdown | "
             "% días invertido |", "|---|---|---:|---:|---:|---:|---:|"]
    for wname in ("validation", "test"):
        s, e = cmp.windows()[wname]
        w = cmp.wide(long, 1, "clf", s, e)
        wr = cmp.wide(long, 1, "reg", s, e)  # su columna y es R(t, 1)
        ret = wr["y"].reindex(w.index).values
        pos = (w[c].values > 0.5).astype(float)
        cost = np.abs(np.diff(np.r_[0, pos])) * 0.0005
        for name, rr in (("Buy & Hold", ret), (f"Exposición si P>50% ({c})", pos * ret - cost)):
            eq = np.cumprod(1 + rr)
            ann = eq[-1] ** (252 / len(rr)) - 1
            vol = np.std(rr) * np.sqrt(252)
            dd = (eq / np.maximum.accumulate(eq) - 1).min()
            inv = 1.0 if name == "Buy & Hold" else pos.mean()
            lines.append(f"| {wname} | {name} | {ann:.2%} | {vol:.2%} | {ann / vol if vol else np.nan:.2f} | "
                         f"{dd:.2%} | {inv:.0%} |")
    return lines


def build_all_reports() -> dict:
    long = cmp.load_oos()
    data = read_parquet(path("data_processed") / "dataset.parquet")
    win = cmp.windows()
    sel = cmp.select_production(long)
    write_json({"generated_at_utc": utc_now_str(), "selection": sel,
                "rule": ("Ventana de validación 2010-2020: mejor baseline por log loss (clasificación) / MSE "
                         "(regresión); un modelo avanzado solo lo sustituye si lo mejora con p DM < 0,10")},
               path("models") / "selection.json")
    final_meta = read_json(path("reports") / "experiments" / "final_models.json", {})
    tuning = read_json(path("reports") / "experiments" / "tuning.json", {})
    ablation = read_json(path("reports") / "experiments" / "ablation.json", {})
    fig_dir = path("figures")
    summary = {"generated_at_utc": utc_now_str(), "windows": {k: [str(v[0].date()), str(v[1].date()) if v[1] is not None
                                                              else None] for k, v in win.items()},
               "selection": sel, "horizons": {}}
    tables: dict = {}
    for h in horizons():
        hs: dict = {}
        ref_clf, ref_reg = sel[h]["clf_best_baseline"], sel[h]["reg_best_baseline"]
        for wname in ("validation", "test"):
            s, e = win[wname]
            wc, wr = cmp.wide(long, h, "clf", s, e), cmp.wide(long, h, "reg", s, e)
            tc, tr = cmp.clf_table(wc, h, ref_clf), cmp.reg_table(wr, h, ref_reg)
            tables[(h, wname)] = (tc, tr, wc, wr)
            reg_g = cmp.regimes(data, wc.index)
            sel_c, sel_r = sel[h]["clf_candidate"], sel[h]["reg_model"]
            clf_c = list(dict.fromkeys([sel_c, ref_clf, "hist_mean", sel[h]["clf_best_advanced"], "xgboost+isotonic",
                                        "lightgbm+isotonic"]))
            clf_c = [c for c in clf_c if c in wc]
            reg_c = [c for c in dict.fromkeys([sel_r, ref_reg, "hist_mean", sel[h]["reg_best_advanced"], "xgboost",
                                               "lightgbm"]) if c in wr]
            hs[wname] = {
                "ref_clf": ref_clf, "ref_reg": ref_reg,
                "clf": tc.replace({np.nan: None}).to_dict(orient="index"),
                "reg": tr.replace({np.nan: None}).to_dict(orient="index"),
                "by_year_clf": cmp.grouped_metric(wc, wc["fold"], "clf", clf_c).to_dict(orient="index"),
                "by_year_reg": cmp.grouped_metric(wr, wr["fold"], "reg", reg_c).to_dict(orient="index"),
                "by_trend_clf": cmp.grouped_metric(wc, reg_g["trend"], "clf", clf_c).to_dict(orient="index"),
                "by_vol_clf": cmp.grouped_metric(wc, reg_g["vol"], "clf", clf_c).to_dict(orient="index"),
                "by_trend_reg": cmp.grouped_metric(wr, reg_g["trend"].reindex(wr.index), "reg", reg_c).to_dict(
                    orient="index"),
                "by_vol_reg": cmp.grouped_metric(wr, reg_g["vol"].reindex(wr.index), "reg", reg_c).to_dict(
                    orient="index"),
                "reliability": cmp.reliability(wc, sel_c).replace({np.nan: None}).to_dict(orient="records"),
                "period": [str(wc.index.min().date()), str(wc.index.max().date())], "n_clf": len(wc), "n_reg": len(wr),
            }
            # Residuos de regresión del modelo elegido: intervalo empírico del 80 % para la app.
            res = (wr["y"] - wr[sel_r]).values
            hs[wname]["residual_q10_q90"] = [float(np.quantile(res, 0.1)), float(np.quantile(res, 0.9))]
        # Etiquetas de confianza / calibración para la interfaz (criterios documentados en MODEL_CARD).
        tc_v, tc_t = tables[(h, "validation")][0], tables[(h, "test")][0]
        sel_c = sel[h]["clf_candidate"]
        ece_t = float(tc_t.loc[sel_c, "ece"])
        calib = "buena" if ece_t < 0.03 else ("moderada" if ece_t < 0.06 else "baja")
        if sel[h]["clf_is_baseline"]:
            skill = "sin ventaja demostrada frente a referencias simples"
        else:
            rv, rt = tc_v.loc[sel_c], tc_t.loc[sel_c]
            sig = (rv["d_log_loss"] < 0 and rv["dm_p_log_loss"] < 0.05) and (rt["d_log_loss"] < 0 and
                                                                           rt["dm_p_log_loss"] < 0.05)
            skill = ("ventaja estadísticamente significativa" if sig else
                     "ventaja no concluyente" if rt["d_log_loss"] < 0 else "sin ventaja en el test final")
        auc_ci = tc_t.loc[sel_c].get("auc_ci")
        auc_lo = auc_ci[0] if isinstance(auc_ci, tuple) else np.nan
        # Alta: calibración buena + ventaja significativa en validación y test.
        # Moderada: calibración aceptable + capacidad de discriminación demostrada en el test (IC95% AUC > 0,5).
        # Baja: en cualquier otro caso (incluida una ventaja no concluyente o el uso de un baseline).
        if calib == "buena" and skill == "ventaja estadísticamente significativa":
            level = "Alta"
        elif calib in ("buena", "moderada") and auc_lo > 0.5 and skill != "sin ventaja en el test final":
            level = "Moderada"
        else:
            level = "Baja"
        def _vs_hist(wname):
            w_ = tables[(h, wname)][2]
            a_ = cmp._logloss_vec(w_[sel_c].values, w_["y"].values)
            b_ = cmp._logloss_vec(w_["hist_mean"].values, w_["y"].values)
            return {"d_pct": float(100 * (a_.mean() / b_.mean() - 1)),
                    "p_value": diebold_mariano(a_, b_, h)["p_value"] if sel_c != "hist_mean" else None}

        vs_hist = {"validation": _vs_hist("validation"), "test": _vs_hist("test")}
        beats_hist = all(v["p_value"] is not None and v["p_value"] < 0.05 and v["d_pct"] < 0 for v in vs_hist.values())
        if level == "Baja" and beats_hist and calib in ("buena", "moderada") and auc_lo > 0.5:
            level = "Moderada"  # supera con significación a la frecuencia histórica en validación y test
        hs["confidence"] = {"level": level, "calibration": calib, "ece_test": ece_t, "skill": skill,
                            "vs_hist_mean": vs_hist, "beats_hist_mean": beats_hist,
                            "auc_test": float(tc_t.loc[sel_c, "roc_auc"]),
                            "auc_test_ci": list(auc_ci) if isinstance(auc_ci, tuple) else None,
                            "accuracy_test": float(tc_t.loc[sel_c, "accuracy"]),
                            "base_rate_test": float(tc_t.loc[sel_c, "base_rate"])}
        # Figuras
        rel_v = cmp.reliability(tables[(h, "validation")][2], sel_c)
        rel_t = cmp.reliability(tables[(h, "test")][2], sel_c)
        _plot_reliability(rel_v, rel_t, f"Fiabilidad h={h} ({sel_c})", fig_dir / f"reliability_h{h}.png")
        full_c = cmp.wide(long, h, "clf", win["tuning"][0], None)
        year_c = [c for c in dict.fromkeys([sel_c, sel[h]["clf_best_baseline"], "hist_mean",
                                             sel[h]["clf_best_advanced"]]) if c in full_c]
        by_year = cmp.grouped_metric(full_c, full_c["fold"], "clf", year_c)
        _plot_by_year(by_year, year_c, f"Log loss por año (h={h})", fig_dir / f"logloss_by_year_h{h}.png")
        hs["by_year_full_clf"] = by_year.to_dict(orient="index")
        summary["horizons"][str(h)] = hs

    write_json(summary, path("reports") / "metrics_summary.json")
    _write_baseline_report(tables, sel, final_meta)
    _write_comparison_report(tables, sel, long, summary)
    _write_validation_report(long, tuning, ablation, final_meta, tables, sel)
    log.info("Informes generados")
    return summary


# ---------------------------------------------------------------------------------------------
# Informes Markdown
# ---------------------------------------------------------------------------------------------

def _header(title: str) -> list[str]:
    return [f"# {title}", "", f"> Generado automáticamente por `python -m scripts.run_experiments --stage report` "
            f"el {utc_now_str()} a partir de `data/processed/backtest/oos_predictions.parquet`. Las cifras son "
            "resultados reales fuera de muestra; no editar a mano.", ""]


def _periods_lines() -> list[str]:
    w = cmp.windows()
    v = get_config()["validation"]
    return [f"- Entrenamiento: ventana expansiva desde {v['train_start']}, reentrenamiento anual (1 de enero).",
            f"- Ventana de ajuste de hiperparámetros (OOS): {w['tuning'][0].date()} → {w['tuning'][1].date()}.",
            f"- Ventana de validación / selección (OOS): {w['validation'][0].date()} → {w['validation'][1].date()}.",
            f"- Test final (OOS, no usado en decisiones): {w['test'][0].date()} → última sesión con objetivo vencido.",
            f"- Purgado de h sesiones + embargo de {v['embargo_sessions']} sesiones entre entrenamiento y test."]


def _write_baseline_report(tables, sel, meta) -> None:
    L = _header("BASELINE_REPORT")
    L += ["## 1. Metodología", "",
          "Los baselines son la referencia obligatoria para aceptar o rechazar cualquier modelo avanzado. Usan "
          "exactamente los mismos objetivos, fechas, datos disponibles, reglas de validación walk-forward y "
          "métricas que los modelos avanzados.", ""] + _periods_lines()
    L += ["", "## 2. Modelos de referencia", "",
          "| Baseline | Clasificación (P subida) | Regresión (retorno esperado) |", "|---|---|---|",
          "| `zero` | 0,5 constante (sin información) | 0 |",
          "| `hist_mean` | frecuencia histórica expansiva de subidas con objetivos ya vencidos en t | media "
          "histórica expansiva de R(t,h) con objetivos vencidos en t |",
          "| `logistic` / `linear` | regresión logística L2 | regresión lineal Ridge (L2) |", "",
          "Los lineales imputan la mediana y estandarizan dentro de cada ventana de entrenamiento. Sus parámetros "
          "de regularización y su conjunto de variables se eligieron igual que en los modelos avanzados "
          "(ajuste en 2000-2009, conjunto de variables en 2010-2020).", "", "### Parámetros por horizonte", "",
          "| Horizonte | Logística (C, conjunto) | Lineal (alpha, conjunto) |", "|---:|---|---|"]
    for h in horizons():
        lg = meta.get("models", {}).get(f"clf|logistic|{h}", {})
        ln = meta.get("models", {}).get(f"reg|linear|{h}", {})
        L.append(f"| {h} | C={lg.get('params', {}).get('C')}, {lg.get('feature_set')} ({lg.get('n_features')} vars) | "
                 f"alpha={ln.get('params', {}).get('alpha')}, {ln.get('feature_set')} ({ln.get('n_features')} vars) |")
    L += ["", "## 3. Métricas por horizonte (solo baselines)", ""]
    for h in horizons():
        L += [f"### Horizonte {H_LABEL[h]}", ""]
        for wname in ("validation", "test"):
            tc, tr, wc, _ = tables[(h, wname)]
            base_c = tc[tc["baseline"]]
            base_r = tr[tr["baseline"]]
            L += [f"**{wname.capitalize()}** ({wc.index.min().date()} → {wc.index.max().date()}, "
                  f"referencia = `{sel[h]['clf_best_baseline']}` / `{sel[h]['reg_best_baseline']}`)", ""]
            L += _md_table(base_c, CLF_COLS[:9]) + [""] + _md_table(base_r, REG_COLS[:6]) + [""]
    L += ["## 4. Resultados y lectura", ""]
    for h in horizons():
        tc_v = tables[(h, "validation")][0]
        tc_t = tables[(h, "test")][0]
        L.append(f"- h={h}: mejor baseline de clasificación en validación `{sel[h]['clf_best_baseline']}` "
                 f"(log loss {tc_v.loc[sel[h]['clf_best_baseline'], 'log_loss']:.4f}; en test "
                 f"{tc_t.loc[sel[h]['clf_best_baseline'], 'log_loss']:.4f}). Mejor baseline de regresión "
                 f"`{sel[h]['reg_best_baseline']}`. Tasa de subidas en test: {tc_t['base_rate'].iloc[0]:.1%}.")
    L += ["", "## 5. Limitaciones", "",
          "- Con horizontes de 20 y 60 sesiones las observaciones diarias se solapan: el número efectivo de "
          "observaciones independientes es aproximadamente N/h (p. ej. ~25 en 60 sesiones dentro del test).",
          "- La media histórica expansiva arrastra la deriva alcista de largo plazo del índice; en mercados "
          "bajistas prolongados es una mala referencia y en alcistas es difícil de batir.",
          "- La regresión logística/lineal es una referencia lineal; no captura interacciones.", ""]
    (DOCS / "BASELINE_REPORT.md").write_text("\n".join(L), encoding="utf-8")


def _write_comparison_report(tables, sel, long, summary) -> None:
    L = _header("MODEL_COMPARISON_REPORT")
    L += ["## Cómo leer este informe", "",
          "- Todas las filas de una tabla usan exactamente las mismas fechas y observaciones.",
          "- `ref` = mejor baseline en la ventana de validación (se mantiene la misma referencia en el test).",
          "- Δ = métrica del candidato − métrica de la referencia (en log loss/Brier/MSE, negativo = mejor).",
          "- p DM = p-valor bilateral de Diebold-Mariano con varianza HAC (Newey-West, retardo ≥ h−1) y "
          "corrección HLN. p Clark-West: contraste unilateral frente a la media histórica (modelos anidados).",
          "- IC95%: bootstrap por bloques móviles (bloque = max(20, 2h) sesiones, 300 réplicas).",
          "- Sufijo `+sigmoid` / `+isotonic`: probabilidad calibrada walk-forward (calibrador entrenado solo con "
          "predicciones OOS de años anteriores).", ""] + _periods_lines() + [""]
    answers = []
    for h in horizons():
        s = sel[h]
        L += [f"## Horizonte {H_LABEL[h]}", ""]
        for wname in ("validation", "test"):
            tc, tr, wc, wr = tables[(h, wname)]
            L += [f"### {wname.capitalize()} — clasificación (ref = `{s['clf_best_baseline']}`, "
                  f"{wc.index.min().date()} → {wc.index.max().date()})", ""]
            L += _md_table(tc.sort_values("log_loss"), CLF_COLS) + [""]
            L += [f"### {wname.capitalize()} — regresión (ref = `{s['reg_best_baseline']}`)", ""]
            L += _md_table(tr.sort_values("rmse"), REG_COLS) + [""]
        hs = summary["horizons"][str(h)]
        L += [f"### Resultados por régimen de mercado (test, clasificación, log loss)", ""]
        for key, title in (("by_trend_clf", "Tendencia (retorno 60 sesiones en t)"),
                           ("by_vol_clf", "Volatilidad (VIX en t)")):
            g = pd.DataFrame(hs["test"][key]).T
            if g.empty:
                continue
            cols = [c for c in g.columns if c.endswith("|log_loss")]
            L += [f"**{title}**", "", "| Régimen | N | " + " | ".join(c.replace("|log_loss", "") for c in cols) + " |",
                  "|---|---:|" + "|".join("---:" for _ in cols) + "|"]
            for idx, row in g.iterrows():
                L.append(f"| {idx} | {int(row['n'])} | " + " | ".join(_f(row[c]) for c in cols) + " |")
            L.append("")
        L += [f"![Fiabilidad h={h}](../reports/figures/reliability_h{h}.png)",
              f"![Log loss por año h={h}](../reports/figures/logloss_by_year_h{h}.png)", ""]
        # Respuestas automáticas basadas en las cifras
        tc_v, tc_t = tables[(h, "validation")][0], tables[(h, "test")][0]
        tr_v, tr_t = tables[(h, "validation")][1], tables[(h, "test")][1]
        adv = [c for c in tc_v.index if not cmp.is_baseline(c)]
        adv_best_v = min(adv, key=lambda c: tc_v.loc[c, "log_loss"])
        adv_reg = [c for c in tr_v.index if not cmp.is_baseline(c)]
        adv_reg_best = min(adv_reg, key=lambda c: tr_v.loc[c, "rmse"])
        answers.append({
            "h": h, "best_baseline_clf": s["clf_best_baseline"], "best_baseline_reg": s["reg_best_baseline"],
            "best_adv_clf": adv_best_v, "verdict_clf": _verdict_clf(tc_v.loc[adv_best_v], tc_t.loc[adv_best_v]),
            "best_adv_reg": adv_reg_best,
            "verdict_reg": (f"validación Δ%MSE {tr_v.loc[adv_reg_best, 'pct_d_mse']:+.2f}% (p DM "
                            f"{_f(tr_v.loc[adv_reg_best, 'dm_p_mse'], 3)}); test Δ%MSE "
                            f"{tr_t.loc[adv_reg_best, 'pct_d_mse']:+.2f}% (p DM {_f(tr_t.loc[adv_reg_best, 'dm_p_mse'], 3)})"),
            "selected_clf": s["clf_candidate"], "selected_reg": s["reg_model"],
            "years_adv_better": _years_better(summary["horizons"][str(h)]["by_year_full_clf"], adv_best_v,
                                              s["clf_best_baseline"]),
        })
    L += ["## Respuestas a las preguntas clave", ""]
    L.append("Las respuestas se derivan automáticamente de las tablas anteriores (validación = selección; "
             "test = confirmación).")
    L.append("")
    L.append("| h | 1. Mejor baseline (clf / reg) | 2-4. Mejor avanzado y veredicto (clf) | Regresión: mejor avanzado "
             "vs ref | 5. Años en que el avanzado bate al baseline (2000-hoy) | 7. Seleccionado para producción "
             "(clf / reg) |")
    L.append("|---:|---|---|---|---|---|")
    for a in answers:
        L.append(f"| {a['h']} | `{a['best_baseline_clf']}` / `{a['best_baseline_reg']}` | `{a['best_adv_clf']}`: "
                 f"{a['verdict_clf']} | `{a['best_adv_reg']}`: {a['verdict_reg']} | {a['years_adv_better']} | "
                 f"`{a['selected_clf']}` / `{a['selected_reg']}` |")
    L += ["", "6. **Relevancia estadística**: solo se considera convincente una mejora con Δ log loss < 0 y "
          "p DM < 0,05 tanto en validación como en test. Ver columna de veredicto.",
          "8. **Limitaciones**: ver docs/LIMITATIONS.md (pocas observaciones independientes a 20/60 sesiones, "
          "cambios de régimen, datos gratuitos sin constituyentes históricos ni opciones detalladas).", ""]
    L += _buy_and_hold_annex(long, sel)
    write_json(answers, path("reports") / "experiments" / "comparison_answers.json")
    (DOCS / "MODEL_COMPARISON_REPORT.md").write_text("\n".join(L), encoding="utf-8")


def _years_better(by_year: dict, cand: str, ref: str) -> str:
    df = pd.DataFrame(by_year).T
    a, b = f"{cand}|log_loss", f"{ref}|log_loss"
    if a not in df or b not in df:
        return "-"
    better = int((df[a] < df[b]).sum())
    return f"{better}/{len(df)}"


def _write_validation_report(long, tuning, ablation, meta, tables, sel) -> None:
    L = _header("VALIDATION_REPORT")
    L += ["## 1. Diseño", ""] + _periods_lines() + [
        "- Prohibida la división aleatoria: pliegues por año natural, ventana de entrenamiento expansiva.",
        "- Purgado: una fila t entra en el entrenamiento de un pliegue solo si t + h + embargo < primera sesión "
        "del test, de modo que su objetivo era conocido y no se solapa con el periodo evaluado "
        "(`src/validation/splits.py`, comprobado en `tests/test_validation.py`).",
        "- Escalado e imputación (modelos lineales) ajustados dentro de cada ventana de entrenamiento.",
        "- Selección de variables/fuentes: solo con la ventana de validación (ablación por familias).",
        "- Hiperparámetros: solo con la ventana de ajuste. El test final no se usa en ninguna decisión.",
        "- Calibración: el calibrador del año Y se ajusta con predicciones OOS cuyo objetivo venció antes del "
        "1 de enero de Y.", "", "## 2. Pliegues", ""]
    sample = long[(long["model"] == "xgboost") & (long["task"] == "clf")]
    L += ["| Pliegue (año test) | " + " | ".join(f"N train h={h}" for h in horizons()) + " | Fin de train (h=1) |",
          "|---|" + "|".join("---:" for _ in horizons()) + "|---|"]
    for fold, g in sample.groupby("fold"):
        cells = []
        for h in horizons():
            gh = g[g["horizon"] == h]
            cells.append(str(int(gh["n_train"].iloc[0])) if len(gh) else "-")
        g1 = g[g["horizon"] == 1]
        te = pd.to_datetime(g1["train_end"].iloc[0]).date() if len(g1) else "-"
        L.append(f"| {fold} | " + " | ".join(cells) + f" | {te} |")
    L += ["", "## 3. Ajuste de hiperparámetros (ventana 2000-2009)", "",
          f"Métrica: {tuning.get('metric')}. Conjunto de variables: `{tuning.get('feature_set')}` "
          f"({tuning.get('n_features')} variables). Tiempo: {tuning.get('elapsed_s')} s.", "",
          "| Clave (tarea|modelo|h) | Mejores parámetros | Pérdida |", "|---|---|---:|"]
    for k, v in tuning.get("best", {}).items():
        p = {kk: vv for kk, vv in v["params"].items() if kk in ("C", "alpha", "max_depth", "n_estimators",
                                                                   "min_child_weight", "num_leaves",
                                                                   "min_child_samples")}
        L.append(f"| {k} | {p} | {_f(v['tuning_loss'], 6)} |")
    L += ["", "## 4. Ablación de fuentes / familias de variables (ventana 2010-2020)", "",
          f"Conjuntos disponibles: {ablation.get('available_sets')}. Nº de variables: {ablation.get('n_features')}.",
          "", "| Tarea|modelo|h | " + " | ".join(ablation.get("n_features", {}).keys()) + " | Elegido |",
          "|---|" + "|".join("---:" for _ in ablation.get("n_features", {})) + "|---|"]
    rows = pd.DataFrame(ablation.get("all", []))
    if not rows.empty:
        for (task, model, h), g in rows.groupby(["task", "model", "horizon"]):
            vals = {r.feature_set: r.val_loss for r in g.itertuples()}
            cells = [_f(vals.get(s), 6) for s in ablation["n_features"]]
            L.append(f"| {task}|{model}|{h} | " + " | ".join(cells) + f" | "
                     f"{ablation['choice'][f'{task}|{model}|{h}']['feature_set']} |")
    L += ["", "## 5. Calibración (ventana de validación, log loss / ECE)", "",
          "| h | Modelo | sin calibrar | sigmoide | isotónica |", "|---:|---|---|---|---|"]
    for h in horizons():
        tc = tables[(h, "validation")][0]
        for m in ("logistic", "xgboost", "lightgbm"):
            cells = []
            for cal in ("", "+sigmoid", "+isotonic"):
                c = f"{m}{cal}"
                cells.append(f"{tc.loc[c, 'log_loss']:.4f} / {tc.loc[c, 'ece']:.3f}" if c in tc.index else "-")
            L.append(f"| {h} | {m} | " + " | ".join(cells) + " |")
    L += ["", "## 6. Selección final (solo validación)", "", "| h | Clasificación | Calibración | Regresión |",
          "|---:|---|---|---|"]
    for h in horizons():
        s = sel[h]
        L.append(f"| {h} | `{s['clf_model']}` | {s['calibration']} | `{s['reg_model']}` |")
    L += ["", "## 7. Controles anti-fuga", "",
          "- `tests/test_leakage.py`: recalcular las variables truncando el futuro produce valores idénticos.",
          "- `tests/test_validation.py`: ningún objetivo de entrenamiento se solapa con el test; folds disjuntos.",
          "- `tests/test_leakage.py`: la media histórica en t solo usa objetivos vencidos en t; las variables macro "
          "solo se usan desde la sesión siguiente a su primera publicación.",
          "- `tests/test_calibration_evaluation.py`: el calibrador de cada año solo ve predicciones con objetivo "
          "vencido (alterar el futuro no cambia la calibración del pasado).", ""]
    (DOCS / "VALIDATION_REPORT.md").write_text("\n".join(L), encoding="utf-8")
