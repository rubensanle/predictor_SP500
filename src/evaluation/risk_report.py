"""Informe del bloque A (riesgo): docs/RISK_REPORT.md + figuras. Generado a partir de resultados reales."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from src.utils.config import PROJECT_ROOT, get_model_config, horizons, path  # noqa: E402
from src.utils.io import utc_now_str  # noqa: E402

DOCS = PROJECT_ROOT / "docs"


def _f(x, nd=4, pct=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "-"
    return f"{x:.{max(nd - 2, 0)}%}" if pct else f"{x:.{nd}f}"


def _fig_vol(long: pd.DataFrame, h: int, model: str, out) -> None:
    df = long[(long["horizon"] == h) & (long["target"] == "vol") & (long["date"] >= "2021-01-01")]
    w = df.pivot_table(index="date", columns="model", values="pred")
    y = df.drop_duplicates("date").set_index("date")["y"]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    ax.plot(y.index, np.exp(y), color="#999", lw=0.8, label="Volatilidad realizada")
    if model in w:
        ax.plot(w.index, np.exp(w[model]), color="#2a6f97", lw=1.4, label=f"Predicción ({model})")
    if "hist_mean" in w:
        ax.plot(w.index, np.exp(w["hist_mean"]), color="#e07a1f", lw=1, ls="--", label="Media histórica")
    ax.set_ylabel("Volatilidad anualizada")
    ax.set_title(f"Volatilidad de las próximas {h} sesiones (test 2021-hoy)", fontsize=10)
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(out, dpi=110)
    plt.close(fig)


def write_risk_report(summary: dict, long: pd.DataFrame) -> None:
    fig_dir = path("figures")
    thr = get_model_config()["block_a"]["crash_thresholds"]
    L = ["# RISK_REPORT (bloque A: volatilidad, rango probable y caídas fuertes)", "",
         f"> Generado automáticamente por `python -m scripts.run_experiments --stage risk` el {utc_now_str()} a partir "
         "de `data/processed/backtest/risk_oos.parquet`. Cifras reales fuera de muestra.", "",
         "Protocolo idéntico al de la dirección: walk-forward anual con purgado/embargo, ajuste 2000-2009, selección "
         "2010-2020 (un candidato sustituye al baseline solo si mejora con p DM < 0,10) y test 2021-hoy. "
         "Excepción: las salidas marcadas con * se adoptaron por la regla preregistrada de una ronda de investigación "
         "(ver notas).", "",
         "## Resumen de la selección", "",
         "| h | Volatilidad (confianza) | Caída fuerte (umbral, confianza) | Rango 80 % (confianza) |",
         "|---:|---|---|---|"]
    for h in horizons():
        hs = summary["horizons"][str(h)]
        star = r"\*" if hs["vol"].get("adopted_by") else ""
        L.append(f"| {h} | `{hs['vol']['selected']}`{star} ({hs['vol']['confidence']}) | `{hs['crash']['selected']}` "
                 f"({thr[h]:.0%}, {hs['crash']['confidence']}) | `{hs['range']['selected']}` "
                 f"({hs['range']['confidence']}) |")
    for h in horizons():
        hs = summary["horizons"][str(h)]
        L += ["", f"## Horizonte {h} sesiones", ""]
        for wname in ("validation", "test"):
            v = hs["vol"][wname]
            L += [f"**Volatilidad — {wname}** ({v['period'][0]} → {v['period'][1]}, referencia `{v['ref']}`; "
                  "objetivo log-volatilidad)", "",
                  "| Candidato | N | RMSE (log) | R² vs ref | R² vs media | Correlación | p DM |",
                  "|---|---:|---:|---:|---:|---:|---:|"]
            for c, r in sorted(v["table"].items(), key=lambda kv: kv[1]["mse_log"]):
                L.append(f"| {c} | {r['n']} | {_f(r['rmse_log'])} | {_f(r['r2_vs_ref'], 3)} | {_f(r['r2_vs_hist'], 3)} | "
                         f"{_f(r['corr'], 3)} | {_f(r['dm_p'], 3)} |")
            L.append("")
        for wname in ("validation", "test"):
            c_ = hs["crash"][wname]
            L += [f"**Caída fuerte (R < {thr[h]:.0%}) — {wname}** (referencia `hist_mean`)", "",
                  "| Candidato | N | Frecuencia | Log loss | Brier | AUC | IC95% AUC | ECE | Δ log loss | p DM |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
            for c, r in sorted(c_["table"].items(), key=lambda kv: kv[1]["log_loss"]):
                L.append(f"| {c} | {r['n']} | {_f(r['base_rate'], 3, True)} | {_f(r['log_loss'])} | {_f(r['brier'])} | "
                         f"{_f(r['auc'], 3)} | [{_f(r['auc_ci'][0], 3)}, {_f(r['auc_ci'][1], 3)}] | {_f(r['ece'], 3)} | "
                         f"{_f(r['d_log_loss'])} | {_f(r['dm_p'], 3)} |")
            L.append("")
        for wname in ("validation", "test"):
            r_ = hs["range"][wname]["table"]
            L += [f"**Rango del 80 % — {wname}**", "",
                  "| Método | N | Cobertura (objetivo 80 %) | Por debajo | Por encima | Anchura media | Pinball | Δ% pinball | p DM |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
            for c in ("uncond", "vol_scaled"):
                r = r_[c]
                L.append(f"| {c} | {r['n']} | {_f(r['coverage'], 3, True)} | {_f(r['below'], 3, True)} | "
                         f"{_f(r['above'], 3, True)} | {_f(r['mean_width'], 3, True)} | {_f(r['pinball'], 5)} | "
                         f"{_f(r.get('d_pinball_pct'), 2)} | {_f(r.get('dm_p'), 3)} |")
            L.append("")
        _fig_vol(long, h, hs["vol"]["selected"], fig_dir / f"risk_vol_h{h}.png")
        L.append(f"![Volatilidad h={h}](../reports/figures/risk_vol_h{h}.png)")
    L += ["", "## Notas", ""]
    for h in horizons():
        v = summary["horizons"][str(h)]["vol"]
        if v.get("adopted_by"):
            L.append(rf"- \* Volatilidad a {h} sesiones: `{v['selected']}` adoptado por {v['adopted_by']}. La regla del "
                     f"bloque A habría elegido `{v.get('rule_selected')}`.")
    L += [
          "- La volatilidad realizada a 1 sesión es |r|·√252: muy ruidosa; su R² es necesariamente bajo.",
          "- Una caída fuerte es un suceso poco frecuente: el log loss y el Brier están dominados por la tasa base; el "
          "AUC (con su IC por bloques) indica la capacidad de ordenar los días de mayor riesgo.",
          "- La cobertura del rango se evalúa con observaciones solapadas: con h = 60 hay pocas ventanas "
          "independientes en el test.", ""]
    (DOCS / "RISK_REPORT.md").write_text("\n".join(L), encoding="utf-8")
