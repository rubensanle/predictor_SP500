"""Ronda 5: fiabilidad e incertidumbre de las salidas (independiente de la selección de modelos).

1. Evidencia histórica de las probabilidades: "cuando el sistema dijo ~X %, ¿cuántas veces subió?", con IC de
   Wilson sobre el tamaño muestral efectivo (n/h, porque las ventanas de h sesiones se solapan).
2. Calibración por régimen: frecuencia observada frente a probabilidad media en cada régimen de volatilidad y
   tendencia. Muestra cuándo la probabilidad publicada es menos fiable.
3. Intervalos de retorno conformales adaptativos por régimen (Mondrian ACI) sobre el rango del 80 % condicionado
   a la volatilidad: cada cola (10 % / 90 %) se ensancha o estrecha online según los fallos ya vencidos de su
   régimen. γ se elige en 2000-2009.

Salida: reports/reliability_summary.json (consumido por la app).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.evaluation.metrics import evidence_table, wilson_interval
from src.models.risk import pinball
from src.utils.config import get_config, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
REGIME_LABELS = {0: "volatilidad baja", 1: "volatilidad media", 2: "volatilidad alta"}


def write_current_regime(data: pd.DataFrame) -> dict:
    """Régimen de la última sesión (solo etiquetas derivadas, sin datos de mercado): lo usa la app para avisar de
    si la probabilidad publicada ha sido históricamente menos fiable en este contexto."""
    last = data[["reg_vol_tercile", "reg_trend_up"]].dropna().tail(1)
    if last.empty:
        return {}
    vt, tr = float(last["reg_vol_tercile"].iloc[0]), float(last["reg_trend_up"].iloc[0])
    out = {"as_of_date": str(last.index[0].date()), "vol_tercile": int(vt), "vol_label": REGIME_LABELS[int(vt)],
           "trend_up": bool(tr), "trend_label": "tendencia alcista" if tr == 1.0 else "tendencia bajista",
           "generated_at_utc": utc_now_str()}
    write_json(out, path("reports") / "current_regime.json")
    return out


def regime_calibration(p: pd.Series, y: pd.Series, regime: pd.Series, h: int, labels: dict | None = None) -> list[dict]:
    df = pd.DataFrame({"p": p, "y": y, "r": regime.reindex(p.index)}).dropna()
    rows = []
    for r, g in df.groupby("r"):
        n_eff = max(len(g) / h, 1.0)
        freq = float(g["y"].mean())
        lo, hi = wilson_interval(freq * n_eff, n_eff)
        rows.append({"regime": (labels or {}).get(r, str(r)), "n": int(len(g)), "n_eff": round(n_eff, 1),
                     "mean_pred": float(g["p"].mean()), "obs_freq": freq, "ci_low": lo, "ci_high": hi,
                     "gap": float(freq - g["p"].mean()),
                     "pred_inside_ci": bool(lo <= g["p"].mean() <= hi)})
    return rows


def mondrian_aci(q_lo: pd.Series, q_hi: pd.Series, y: pd.Series, end_date: pd.Series, regime: pd.Series,
                 gamma: float, tail: float = 0.10) -> tuple[pd.Series, pd.Series]:
    """ACI por régimen y por cola, con retraso: solo se actualiza con resultados vencidos (end_date ≤ t)."""
    mid = (q_lo + q_hi) / 2
    idx = q_lo.index
    reg = regime.reindex(idx).fillna(-1).values
    log_s = {}  # (régimen, cola) -> log-escala
    lo_out, hi_out = np.empty(len(idx)), np.empty(len(idx))
    ends = pd.DatetimeIndex(end_date.values)
    order = np.argsort(ends.values)
    ptr = 0
    yv = y.values
    for i, t in enumerate(idx):
        while ptr < len(order) and ends[order[ptr]] <= t:
            j = order[ptr]
            ptr += 1
            if np.isnan(yv[j]) or j >= i:
                continue
            r = reg[j]
            miss_lo = float(yv[j] < lo_out[j])
            miss_hi = float(yv[j] > hi_out[j])
            log_s[(r, "lo")] = log_s.get((r, "lo"), 0.0) + gamma * (miss_lo - tail)
            log_s[(r, "hi")] = log_s.get((r, "hi"), 0.0) + gamma * (miss_hi - tail)
        r = reg[i]
        s_lo, s_hi = np.exp(log_s.get((r, "lo"), 0.0)), np.exp(log_s.get((r, "hi"), 0.0))
        lo_out[i] = mid.iloc[i] - s_lo * (mid.iloc[i] - q_lo.iloc[i])
        hi_out[i] = mid.iloc[i] + s_hi * (q_hi.iloc[i] - mid.iloc[i])
    return pd.Series(lo_out, index=idx), pd.Series(hi_out, index=idx)


def _coverage_table(lo, hi, y, regime) -> dict:
    df = pd.DataFrame({"lo": lo, "hi": hi, "y": y, "r": regime.reindex(lo.index)}).dropna()
    inside = (df["y"] >= df["lo"]) & (df["y"] <= df["hi"])
    by = {REGIME_LABELS.get(int(r), str(r)): float(inside[df["r"] == r].mean()) for r in sorted(df["r"].unique())}
    pin = float(np.mean(pinball(df["y"].values, df["lo"].values, 0.10) + pinball(df["y"].values, df["hi"].values, 0.90)))
    return {"coverage": float(inside.mean()), "by_regime": by,
            "max_regime_gap": float(max(abs(v - 0.8) for v in by.values())) if by else np.nan,
            "mean_width": float((df["hi"] - df["lo"]).mean()), "pinball": pin, "n": int(len(df))}


def range_aci(data: pd.DataFrame) -> dict:
    risk = read_parquet(path("data_processed") / "backtest" / "risk_oos.parquet")
    risk["date"] = pd.to_datetime(risk["date"])
    v = get_config()["validation"]
    regime = data["reg_vol_tercile"]
    out = {}
    for h in (5, 20, 60):
        g = risk[(risk["target"] == "range") & (risk["horizon"] == h) & (risk["model"] == "vol_scaled")]
        g = g.set_index("date").sort_index()
        if g.empty:
            continue
        tune = (g.index >= v["oos_start"]) & (g.index <= v["tuning_end"])
        best = None
        for gamma in (0.002, 0.005, 0.01, 0.02, 0.05):
            lo, hi = mondrian_aci(g["q_lo"], g["q_hi"], g["y"], g["end_date"], regime, gamma)
            tab = _coverage_table(lo[tune], hi[tune], g["y"][tune], regime)
            score = tab["max_regime_gap"] + abs(tab["coverage"] - 0.8)
            if best is None or score < best[0]:
                best = (score, gamma, lo, hi)
        _, gamma, lo, hi = best
        res = {"gamma": gamma}
        for wname, (a, b) in {"validation_2010_2020": ("2010-01-01", v["validation_end"]),
                              "test": (v["test_start"], None)}.items():
            m = (g.index >= a) & ((g.index <= b) if b else True)
            res[wname] = {"vol_scaled": _coverage_table(g["q_lo"][m], g["q_hi"][m], g["y"][m], regime),
                          "vol_scaled_aci": _coverage_table(lo[m], hi[m], g["y"][m], regime)}
        val = res["validation_2010_2020"]
        # Diagnóstico (preregistro, sección 8): no decide la producción. Mejora material = brecha por régimen al
        # menos 1 punto menor en validación sin empeorar la pérdida pinball más de un 1 %.
        res["aci_improves_validation"] = bool(
            val["vol_scaled_aci"]["max_regime_gap"] <= val["vol_scaled"]["max_regime_gap"] - 0.01
            and val["vol_scaled_aci"]["pinball"] <= val["vol_scaled"]["pinball"] * 1.01)
        out[str(h)] = res
        log.info("ACI h=%d γ=%s cobertura val %.3f→%.3f, brecha régimen %.3f→%.3f", h, gamma,
                 val["vol_scaled"]["coverage"], val["vol_scaled_aci"]["coverage"],
                 val["vol_scaled"]["max_regime_gap"], val["vol_scaled_aci"]["max_regime_gap"])
    return out


def build_reliability_summary(data: pd.DataFrame) -> dict:
    """Evidencia histórica y calibración por régimen de la probabilidad de subida publicada."""
    from src.evaluation import compare as cmp
    existing = cmp.load_oos()
    sel = read_json(path("models") / "selection.json")["selection"]
    v = get_config()["validation"]
    trend = data["reg_trend_up"].map({1.0: "tendencia alcista", 0.0: "tendencia bajista"})
    out = {"generated_at_utc": utc_now_str(), "horizons": {}}
    for h in (1, 5, 20, 60):
        cand = sel[str(h)]["clf_candidate"]
        model, calib = (cand.split("+") + ["none"])[:2]
        g = existing[(existing["horizon"] == h) & (existing["task"] == "clf") & (existing["model"] == model)]
        g = g.set_index("date").sort_index()
        col = f"pred_{calib}" if f"pred_{calib}" in g else "pred"
        g = g[g["y"].notna()]
        p, y = g[col], g["y"]
        hs = {"candidate": cand}
        for wname, (a, b) in {"oos_2000_hoy": (v["oos_start"], None),
                              "validation_2010_2020": ("2010-01-01", v["validation_end"]),
                              "test": (v["test_start"], None)}.items():
            m = (p.index >= a) & ((p.index <= b) if b else True)
            hs[wname] = {"evidence": evidence_table(p[m].values, y[m].values, h).to_dict("records"),
                         "by_vol_regime": regime_calibration(p[m], y[m], data["reg_vol_tercile"], h, REGIME_LABELS),
                         "by_trend": regime_calibration(p[m], y[m], trend, h)}
        out["horizons"][str(h)] = hs
    out["range_aci"] = range_aci(data)
    write_json(out, path("reports") / "reliability_summary.json")
    return out
