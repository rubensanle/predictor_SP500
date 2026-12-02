"""Ronda 6: figuras de los informes (docs/figures/round6/). Paleta de referencia validada (tres primeras ranuras)."""
from __future__ import annotations

import json

import numpy as np

from src.research.r6_common import fig_path, r6_path

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID, RED = "#191919", "#666666", "#e3e3e3", "#ec4647"


def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                         "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                         "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 10,
                         "axes.titlecolor": INK, "legend.frameon": False, "figure.facecolor": "white"})
    return plt


def _load(name):
    return json.loads(r6_path(name).read_text(encoding="utf-8"))


def fig_calibration():
    plt = _plt()
    tune, ev = _load("calibration_tune.json"), _load("calibration_eval.json")
    methods = ["platt", "platt_pos", "platt_bayes", "citl", "beta", "isotonic", "shrink", "platt_pos_roll10",
               "citl_roll5", "platt_bayes_regime", "platt_pos_pooled_h"]
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.4), sharey=True)
    for i, P in enumerate(("S", "L")):
        for j, h in enumerate((5, 20, 60)):
            ax = axes[i, j]
            key = f"{P}_h{h}"
            vals = [[tune["aggregate"][key][m]["median_d_vs_none"] for m in methods],
                    [ev[f"{P}_decision"][key][m]["median_d_vs_none"] for m in methods],
                    [ev[f"{P}_test"][key][m]["median_d_vs_none"] for m in methods]]
            y = np.arange(len(methods))
            for k, (v, c, lab) in enumerate(zip(vals, (BLUE, ORANGE, AQUA), ("ajuste", "decisión", "test"))):
                ax.barh(y + (k - 1) * 0.27, np.clip(v, -4, 8), height=0.25, color=c, label=lab)
            ax.axvline(0, color=INK2, lw=0.8)
            ax.set_yticks(y)
            ax.set_yticklabels(methods, fontsize=7.5)
            ax.set_title(f"Protocolo {P} · {h} sesiones")
            ax.set_xlim(-4, 8)
    fig.supxlabel("Δ log loss frente a sin calibrar (%, mediana entre las series de cada protocolo)", fontsize=9,
                  color=INK)
    axes[0, 0].legend(loc="lower right", fontsize=8)
    fig.suptitle("Calibración walk-forward: ningún método mejora de forma estable a no calibrar (negativo = mejor)",
                 color=INK, fontsize=10)
    fig.tight_layout()
    fig.savefig(fig_path("calibration_methods.png"), dpi=120)
    plt.close(fig)


def fig_near_constant():
    plt = _plt()
    d = _load("diag_near_constant.json")
    keys = list(d["univariate"])
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for i, k in enumerate(keys):
        u = d["univariate"][k]
        ax[0].scatter([i] * len(u["null_max_by_shift"]), u["null_max_by_shift"], s=14, color=GRID, edgecolor=INK2,
                      linewidth=0.4, label="máximo bajo la nula" if i == 0 else None, zorder=2)
        ax[0].scatter([i], [u["observed_max"]], s=40, color=BLUE, label="máximo observado" if i == 0 else None, zorder=3)
    ax[0].set_xticks(range(len(keys)))
    ax[0].set_xticklabels([k.replace("_h", " h=") for k in keys])
    ax[0].set_ylabel("habilidad OOS (% de log loss)")
    ax[0].set_title("Mejor variable individual frente al azar")
    ax[0].legend(fontsize=8)
    ins = [d["multivariate"][k]["by_C"]["0.001"]["skill_in_sample_pct"] for k in keys]
    oos = [d["multivariate"][k]["by_C"]["0.001"]["skill_oos_pct"] for k in keys]
    x = np.arange(len(keys))
    ax[1].bar(x - 0.2, ins, 0.38, color=BLUE, label="dentro de muestra")
    ax[1].bar(x + 0.2, oos, 0.38, color=ORANGE, label="fuera de muestra")
    ax[1].axhline(0, color=INK2, lw=0.8)
    ax[1].set_xticks(x)
    ax[1].set_xticklabels([k.replace("_h", " h=") for k in keys])
    ax[1].set_title("Todas las variables, logística muy regularizada (C = 0,001)")
    ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_path("diag_near_constant.png"), dpi=120)
    plt.close(fig)


def fig_alt_targets():
    plt = _plt()
    t = _load("tune_results.json")["alt_targets"]
    targets = ["up", "drift", "upm", "dnm", "ext", "crash_ref", "scen", "ret", "voladj", "q50"]
    labels = ["subida", "> deriva", "sube > m", "cae > m", "|r| > e", "cae > e (ref.)", "3 escenarios", "retorno",
              "ret. ajust. vol.", "mediana"]
    fig, axes = plt.subplots(1, 2, figsize=(12, 4), sharey=True)
    for ax, P in zip(axes, ("S", "L")):
        y = np.arange(len(targets))
        for k, (h, c) in enumerate(zip((5, 20, 60), (BLUE, ORANGE, AQUA))):
            v = [t[f"{P}_h{h}"][x]["skill_pct"] for x in targets]
            ax.barh(y + (k - 1) * 0.27, np.clip(v, -12, 20), height=0.25, color=c, label=f"{h} sesiones")
        ax.axvline(0, color=INK2, lw=0.8)
        ax.set_yticks(y)
        ax.set_yticklabels(labels)
        ax.set_xlim(-12, 20)
        ax.set_title(f"Protocolo {P} (ventana de ajuste)")
        ax.set_xlabel("habilidad frente a la referencia incondicional (%; recortado a [−12, 20])")
    axes[0].legend(fontsize=8, loc="lower right")
    fig.suptitle("Objetivos alternativos: la magnitud se predice, la dirección no", color=INK, fontsize=10)
    fig.tight_layout()
    fig.savefig(fig_path("alt_targets_skill.png"), dpi=120)
    plt.close(fig)


def fig_groups():
    plt = _plt()
    g = _load("lines_tune.json")["groups"]
    cols = [k for k in g]
    groups = sorted({gg for k in cols for gg in g[k]["groups"]})
    M = np.full((len(groups), len(cols)), np.nan)
    sig = np.zeros_like(M, bool)
    for j, k in enumerate(cols):
        for i, gg in enumerate(groups):
            if gg in g[k]["groups"]:
                M[i, j] = g[k]["groups"][gg]["delta_vs_core"]
                sig[i, j] = (g[k]["groups"][gg]["p_perm"] <= 1 / 7 + 1e-9) and M[i, j] > 0
    from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
    cmap = LinearSegmentedColormap.from_list("div", [RED, "#efefef", BLUE])
    lim = np.nanpercentile(np.abs(M), 95)
    fig, ax = plt.subplots(figsize=(12, 4.6))
    ax.grid(False)
    im = ax.imshow(np.clip(M, -lim, lim), cmap=cmap, norm=TwoSlopeNorm(0, -lim, lim), aspect="auto")
    for i in range(len(groups)):
        for j in range(len(cols)):
            if np.isnan(M[i, j]):
                ax.text(j, i, "–", ha="center", va="center", color=INK2, fontsize=7)
            elif sig[i, j]:
                ax.text(j, i, "●", ha="center", va="center", color=INK, fontsize=7)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels(groups)
    ax.set_xticks(range(len(cols)))
    tl = {"up": "subida", "ext": "|r|>e", "logvol": "log-vol"}
    ax.set_xticklabels([f"{c.split('_')[0]}·{c.split('_')[1][1:]}\n{tl[c.split('_')[2]]}" for c in cols], fontsize=7)
    fig.colorbar(im, ax=ax, label="Δ habilidad frente al núcleo (puntos de %)")
    ax.set_title("Aportación incremental por grupo (ajuste). ● = Δ > 0 y supera los 6 desplazamientos nulos "
                 "(p = 1/7, el mínimo posible); – = no disponible", fontsize=9)
    fig.tight_layout()
    fig.savefig(fig_path("groups_increment.png"), dpi=120)
    plt.close(fig)


def fig_p1():
    plt = _plt()
    p = _load("lines_tune.json")["post_hoc_p1"]
    names = [k for k in p if isinstance(p[k], dict) and "ci95" in p[k]]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    for i, k in enumerate(names):
        v = p[k]
        c = ORANGE if "observó" in k else BLUE
        ax.plot(v["ci95"], [i, i], color=c, lw=2)
        ax.scatter([v["diff"]], [i], color=c, s=36, zorder=3)
    ax.axvline(0, color=INK2, lw=0.8)
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels(names)
    ax.set_xlabel("P(subida a 60) en tendencia bajista + volatilidad alta − resto (IC 95 % bootstrap de bloques)")
    ax.set_title("H6-P1 (post hoc): el rebote tras caídas solo aparece en algunas décadas")
    fig.tight_layout()
    fig.savefig(fig_path("posthoc_p1.png"), dpi=120)
    plt.close(fig)


def fig_mondrian():
    plt = _plt()
    m = _load("lines_eval.json")["mondrian"]
    fig, axes = plt.subplots(2, 3, figsize=(12, 6.2), sharey=True)
    labels = (("original", INK2, "rango vol_scaled (producción a 5 y 20)"), ("global", BLUE, "conformal global"),
              ("mondrian", ORANGE, "conformal de Mondrian"))
    for i, (w, wl) in enumerate((("S_decision", "2010-2020"), ("test", "test 2021-hoy"))):
        for ax, h in zip(axes[i], ("5", "20", "60")):
            for k, (name, c, lab) in enumerate(labels):
                by = m[h][w][name]["by_vol_tercile"]
                xs = np.arange(3) + (k - 1) * 0.25
                ax.bar(xs, [by[str(r)]["coverage"] for r in (0, 1, 2)], 0.23, color=c, label=lab)
            ax.axhline(0.8, color=INK, lw=0.8, ls="--")
            ax.set_xticks(range(3))
            ax.set_xticklabels(["vol. baja", "media", "alta"])
            ax.set_ylim(0.5, 1.0)
            ax.set_title(f"{h} sesiones · {wl}")
        axes[i, 0].set_ylabel("cobertura del rango del 80 %")
    h_, l_ = axes[0, 0].get_legend_handles_labels()
    fig.legend(h_, l_, loc="upper center", ncol=3, fontsize=8)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(fig_path("mondrian_coverage.png"), dpi=120)
    plt.close(fig)


def fig_selective():
    plt = _plt()
    ev = _load("lines_eval.json")["selective"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.4), sharey=True)
    for ax, h in zip(axes, (5, 20, 60)):
        for name, c, lab in ((f"r5_zoo_h{h}_decision", BLUE, "r5_zoo"), (f"logistic_h{h}_decision", ORANGE,
                                                                           "logística (producción a 20)")):
            cur = ev.get(name)
            if not cur:
                continue
            ax.plot([100 * r["coverage"] for r in cur], [r["delta_pct_vs_base"] for r in cur], marker="o", ms=4,
                    color=c, lw=2, label=lab)
        ax.axhline(0, color=INK2, lw=0.8)
        ax.set_xlabel("cobertura (% de días con señal direccional)")
        ax.set_title(f"{h} sesiones · 2010-2020")
    axes[0].set_ylabel("Δ log loss frente a la base (%)")
    axes[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(fig_path("selective_curves.png"), dpi=120)
    plt.close(fig)


def all_figures():
    for f in (fig_calibration, fig_near_constant, fig_alt_targets, fig_groups, fig_p1, fig_mondrian, fig_selective):
        try:
            f()
        except FileNotFoundError:
            pass
