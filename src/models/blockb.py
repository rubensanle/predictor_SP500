"""Bloque B: intentos de mejorar la predicción de dirección y retorno.

Candidatos (todos evaluados con el mismo walk-forward, ventanas y reglas de selección):
  B1  combo      : media simple de las predicciones de hist_mean, logístico/lineal, XGBoost y LightGBM.
      shrink     : contracción walk-forward hacia el baseline: p = base + w·(señal − base) en escala logit
                   (clasificación) o lineal (regresión); w ∈ [0, 1] se elige cada año SOLO con predicciones
                   OOS pasadas con el objetivo vencido. Con w = 0 es exactamente el baseline.
  B2  parsi_*    : modelos con 5 variables elegidas a priori por la literatura.
  B3  long_*     : variables de precio con historia desde 1953 (más regímenes de mercado).
      panel_*    : las mismas variables, entrenando con el S&P 500 y 8 índices internacionales a la vez.
      hist_mean_long : baseline de media histórica con historia desde 1953.
  B4  nuevas fuentes (macro point-in-time, COT, margen): se evalúan en la ablación de familias.
"""
from __future__ import annotations

import itertools

import numpy as np
import pandas as pd

from src.baselines.baselines import historical_mean_predictions
from src.calibration.calibrators import EPS, walk_forward_calibrate
from src.evaluation.metrics import classification_metrics
from src.features import engineering as fe
from src.models.factory import ModelAdapter
from src.targets.targets import make_targets
from src.utils.config import get_config, get_model_config, horizons, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json
from src.utils.logging_setup import get_logger
from src.validation.splits import Fold, train_test_indices, yearly_folds
from src.validation.walkforward import run_walk_forward

log = get_logger(__name__)

LIN = {"clf": "logistic", "reg": "linear"}
FAMILIES = ("parsi", "long", "panel")


def bcfg() -> dict:
    return get_model_config()["block_b"]


def grid(task: str, base: str) -> list[dict]:
    c = bcfg()
    if base in ("logistic", "linear"):
        g = c["logistic_grid"] if task == "clf" else c["linear_grid"]
        fixed = {}
    else:
        g, fixed = c["xgboost_grid"], c["xgboost_fixed"]
    keys = list(g)
    return [{**fixed, **dict(zip(keys, v))} for v in itertools.product(*(g[k] for k in keys))]


def _feature_list(data: pd.DataFrame, family: str) -> list[str]:
    from src.models.experiments import feature_set
    return feature_set(data, "parsimonious" if family == "parsi" else "long_price")


# ---------------------------------------------------------------------------------------------
# Panel internacional
# ---------------------------------------------------------------------------------------------

def build_intl_frames(feats: list[str]) -> dict[str, pd.DataFrame]:
    """Variables de precio y objetivos de cada índice internacional, en su propio calendario."""
    out = {}
    for m in bcfg()["panel_markets"]:
        p = path("data_processed") / "intl" / f"{m}.parquet"
        if not p.exists():
            continue
        close = read_parquet(p)["close"]
        fake = pd.DataFrame({"GSPC_close": close, "GSPC_high": close, "GSPC_low": close}, index=close.index)
        f = fe.price_trend_oscillators_volatility(fake)[feats]
        tg = make_targets(close, horizons())
        out[m] = pd.concat([f, tg], axis=1)
    return out


def run_panel_walk_forward(data: pd.DataFrame, intl: dict[str, pd.DataFrame], feats: list[str], h: int, task: str,
                           base: str, params: dict, folds: list[Fold]) -> pd.DataFrame:
    vcfg = get_config()["validation"]
    seed, n_jobs = int(get_config()["project"]["seed"]), int(get_config()["project"].get("model_n_jobs", 4))
    ycol = f"up_{h}" if task == "clf" else f"ret_{h}"
    start = pd.Timestamp(bcfg()["long_train_start"])
    embargo_days = int(vcfg["embargo_sessions"]) * 7 // 5 + 1
    parts = []
    for fold in folds:
        tr, te = train_test_indices(data.index, fold, h, int(vcfg["embargo_sessions"]), start)
        tr = tr[data[ycol].iloc[tr].notna().values]
        if len(tr) < int(vcfg["min_train_sessions"]) or len(te) == 0:
            continue
        frames = [data.iloc[tr][feats + [ycol]]]
        for df in intl.values():
            ok = (df.index >= start) & df[ycol].notna() & \
                 (df[f"end_date_{h}"] + pd.Timedelta(days=embargo_days) < fold.test_start)
            frames.append(df.loc[ok, feats + [ycol]])
        train = pd.concat(frames).dropna(subset=[ycol])
        model = ModelAdapter(base, task, params, seed=seed, n_jobs=n_jobs).fit(train[feats], train[ycol])
        pred = model.predict(data.iloc[te][feats])
        parts.append(pd.DataFrame({"pred": pred, "fold": fold.label, "train_end": data.index[tr.max()],
                                   "n_train": len(train)}, index=data.index[te]))
    out = pd.concat(parts).sort_index()
    out["y"] = data[ycol].reindex(out.index)
    out["end_date"] = data[f"end_date_{h}"].reindex(out.index)
    out.index.name = "date"
    return out


def _run(data, intl, family, h, task, base, params, folds) -> pd.DataFrame:
    feats = _feature_list(data, family)
    if family == "panel":
        return run_panel_walk_forward(data, intl, feats, h, task, base, params, folds)
    train_start = bcfg()["long_train_start"] if family == "long" else None
    return run_walk_forward(data, feats, h, task, base, params, folds, train_start=train_start)


def _loss(oos: pd.DataFrame, task: str) -> float:
    df = oos[oos["y"].notna()]
    if task == "clf":
        return classification_metrics(df["pred"].values, df["y"].values)["log_loss"]
    return float(np.mean((df["y"] - df["pred"]) ** 2))


# ---------------------------------------------------------------------------------------------
# Ajuste (ventana 2000-2009) y backtest final
# ---------------------------------------------------------------------------------------------

def stage_tune_b(data: pd.DataFrame) -> dict:
    vcfg = get_config()["validation"]
    folds = yearly_folds(data.index, vcfg["oos_start"], vcfg["tuning_end"])
    intl = build_intl_frames(_feature_list(data, "long"))
    best, rows = {}, []
    for h in horizons():
        for task in ("clf", "reg"):
            for family in FAMILIES:
                for base in (LIN[task], "xgboost"):
                    scores = []
                    for params in grid(task, base):
                        sc = _loss(_run(data, intl, family, h, task, base, params, folds), task)
                        scores.append((sc, params))
                        rows.append({"horizon": h, "task": task, "family": family, "base": base, "params": params,
                                     "loss": sc})
                    sc, params = min(scores, key=lambda x: x[0])
                    best[f"{task}|{family}_{base}|{h}"] = {"params": params, "tuning_loss": sc}
                    log.info("tune-B h=%d %s %s_%s loss=%.5f", h, task, family, base, sc)
    out = {"generated_at_utc": utc_now_str(), "best": best, "all": rows,
           "intl_markets": list(intl), "long_train_start": bcfg()["long_train_start"]}
    write_json(out, path("reports") / "experiments" / "tuning_b.json")
    return out


def final_candidates(data: pd.DataFrame, folds: list[Fold]) -> tuple[list[pd.DataFrame], dict]:
    """Predicciones OOS de los candidatos B2/B3 (formato largo, como stage_final)."""
    tuning = read_json(path("reports") / "experiments" / "tuning_b.json")
    if tuning is None:
        raise FileNotFoundError("Ejecute antes: python -m scripts.run_experiments --stage tune_b")
    cal_cfg = get_config()["calibration"]
    intl = build_intl_frames(_feature_list(data, "long"))
    parts, meta = [], {}
    for h in horizons():
        for task in ("clf", "reg"):
            # Baseline adicional: media histórica con historia desde 1953.
            ycol = f"up_{h}" if task == "clf" else f"ret_{h}"
            pred = historical_mean_predictions(data[ycol], h, start=bcfg()["long_train_start"])
            hm = []
            for fold in folds:
                m = (data.index >= fold.test_start) & (data.index <= fold.test_end)
                hm.append(pd.DataFrame({"pred": pred[m], "fold": fold.label, "train_end": pd.NaT, "n_train": np.nan},
                                       index=data.index[m]))
            oos = pd.concat(hm)
            oos["y"], oos["end_date"] = data[ycol].reindex(oos.index), data[f"end_date_{h}"].reindex(oos.index)
            oos.index.name = "date"
            frames = [("hist_mean_long", oos)]
            for family in FAMILIES:
                for base in (LIN[task], "xgboost"):
                    key = f"{family}_{base}"
                    params = tuning["best"][f"{task}|{key}|{h}"]["params"]
                    frames.append((key, _run(data, intl, family, h, task, base, params, folds)))
                    meta[f"{task}|{key}|{h}"] = {"params": params, "features": _feature_list(data, family),
                                                 "family": family}
            for name, oos in frames:
                oos = oos.copy()
                oos["horizon"], oos["task"], oos["model"] = h, task, name
                if task == "clf":
                    for method in cal_cfg["methods"]:
                        oos[f"pred_{method}"] = (oos["pred"].clip(EPS, 1 - EPS) if name == "hist_mean_long" and
                                                 method != "none" else
                                                 walk_forward_calibrate(oos, method, cal_cfg["min_samples"]))
                parts.append(oos.reset_index())
            log.info("final-B h=%d %s: %d candidatos", h, task, len(frames))
    return parts, meta


def _logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def combination_candidates(long: pd.DataFrame) -> list[pd.DataFrame]:
    """B1: combinación simple y contracción walk-forward hacia la media histórica."""
    cal_cfg = get_config()["calibration"]
    min_n = int(bcfg()["shrink_min_samples"])
    signal_models = ["xgboost", "lightgbm"] + [f"{f}_{b}" for f in FAMILIES for b in ("logistic", "linear", "xgboost")]
    out = []
    for h in horizons():
        for task in ("clf", "reg"):
            df = long[(long["horizon"] == h) & (long["task"] == task)]
            if df.empty or "hist_mean" not in set(df["model"]):
                continue
            piv = df.pivot_table(index="date", columns="model", values="pred")
            ref = df.drop_duplicates("date").set_index("date")[["y", "end_date", "fold"]]
            lin = LIN[task]
            combo_cols = [c for c in ("hist_mean", lin, "xgboost", "lightgbm") if c in piv]
            sig_cols = [c for c in signal_models if c in piv]
            piv = piv.dropna(subset=combo_cols + sig_cols + ["hist_mean"])
            ref = ref.reindex(piv.index)
            combo = piv[combo_cols].mean(axis=1)
            base = piv["hist_mean"]
            signal = piv[sig_cols].mean(axis=1)
            shrink = pd.Series(np.nan, index=piv.index)
            weights = {}
            for fold in sorted(ref["fold"].unique()):
                m = (ref["fold"] == fold).values
                start = piv.index[m].min()
                past = (ref["end_date"] < start) & ref["y"].notna()
                w_best = 0.0
                if past.sum() >= min_n:
                    yb, bb, sb = ref.loc[past, "y"].values, base[past].values, signal[past].values
                    best_loss = np.inf
                    for w in np.linspace(0, 1, 21):
                        if task == "clf":
                            p = 1 / (1 + np.exp(-(_logit(bb) + w * (_logit(sb) - _logit(bb)))))
                            loss = -np.mean(yb * np.log(np.clip(p, EPS, 1)) + (1 - yb) * np.log(np.clip(1 - p, EPS, 1)))
                        else:
                            loss = np.mean((yb - (bb + w * (sb - bb))) ** 2)
                        if loss < best_loss - 1e-12:
                            best_loss, w_best = loss, w
                weights[fold] = w_best
                if task == "clf":
                    lb, ls = _logit(base[m].values), _logit(signal[m].values)
                    shrink[m] = 1 / (1 + np.exp(-(lb + w_best * (ls - lb))))
                else:
                    shrink[m] = base[m].values + w_best * (signal[m].values - base[m].values)
            for name, pred in (("combo", combo), ("shrink", shrink)):
                o = ref.copy()
                o["pred"], o["train_end"], o["n_train"] = pred.values, pd.NaT, np.nan
                o["horizon"], o["task"], o["model"] = h, task, name
                if task == "clf":
                    for method in cal_cfg["methods"]:
                        o[f"pred_{method}"] = walk_forward_calibrate(o, method, cal_cfg["min_samples"])
                out.append(o.reset_index())
            log.info("B1 h=%d %s: pesos de contracción por año %s", h, task,
                     {k: round(v, 2) for k, v in weights.items()})
            write_json({"h": h, "task": task, "weights": weights, "signal_models": sig_cols, "combo_models": combo_cols},
                       path("reports") / "experiments" / f"shrink_weights_{task}_h{h}.json")
    return out


# ---------------------------------------------------------------------------------------------
# Producción (solo se usa si algún candidato del bloque B resulta seleccionado en validación)
# ---------------------------------------------------------------------------------------------

B_NAMES = {f"{f}_{b}" for f in FAMILIES for b in ("logistic", "linear", "xgboost")} | \
    {"hist_mean_long", "combo", "shrink"}


def _shrink_weight(task: str, h: int) -> float:
    """Peso de contracción estimado con TODAS las predicciones OOS vencidas (mismo procedimiento que en el
    backtest, aplicado a todo el histórico disponible)."""
    long = read_parquet(path("data_processed") / "backtest" / "oos_predictions.parquet")
    info = read_json(path("reports") / "experiments" / f"shrink_weights_{task}_h{h}.json")
    df = long[(long["horizon"] == h) & (long["task"] == task)]
    piv = df.pivot_table(index="date", columns="model", values="pred")
    y = df.drop_duplicates("date").set_index("date")["y"].reindex(piv.index)
    piv = piv.dropna(subset=info["signal_models"] + ["hist_mean"])
    y = y.reindex(piv.index)
    ok = y.notna()
    base, sig, yy = piv.loc[ok, "hist_mean"].values, piv.loc[ok, info["signal_models"]].mean(axis=1).values, y[ok].values
    best, w_best = np.inf, 0.0
    for w in np.linspace(0, 1, 21):
        if task == "clf":
            p = 1 / (1 + np.exp(-(_logit(base) + w * (_logit(sig) - _logit(base)))))
            loss = -np.mean(yy * np.log(np.clip(p, EPS, 1)) + (1 - yy) * np.log(np.clip(1 - p, EPS, 1)))
        else:
            loss = np.mean((yy - (base + w * (sig - base))) ** 2)
        if loss < best - 1e-12:
            best, w_best = loss, w
    return float(w_best)


def train_b_part(data: pd.DataFrame, name: str, task: str, h: int, train_standard) -> dict:
    """Entrena un candidato del bloque B con todos los objetivos vencidos.
    `train_standard(data, model, task, h)` entrena los modelos estándar (componentes de combo/shrink)."""
    ycol = f"up_{h}" if task == "clf" else f"ret_{h}"
    long_start = pd.Timestamp(bcfg()["long_train_start"])
    if name == "hist_mean_long":
        rows = data[(data.index >= long_start) & data[ycol].notna()]
        return {"model": name, "adapter": None, "features": [], "hist_mean_value": float(rows[ycol].mean()),
                "n_train": int(len(rows)), "train_end": str(rows.index.max().date())}
    if name == "combo":
        comps = [train_standard(data, m, task, h) for m in ("hist_mean", LIN[task], "xgboost", "lightgbm")]
        return {"model": name, "adapter": None, "features": [], "components": comps,
                "train_end": comps[0]["train_end"]}
    if name == "shrink":
        info = read_json(path("reports") / "experiments" / f"shrink_weights_{task}_h{h}.json")
        signals = [train_b_part(data, m, task, h, train_standard) if m in B_NAMES else train_standard(data, m, task, h)
                   for m in info["signal_models"]]
        return {"model": name, "adapter": None, "features": [], "base": train_standard(data, "hist_mean", task, h),
                "signals": signals, "w": _shrink_weight(task, h), "train_end": signals[0]["train_end"]}
    family, base = name.split("_", 1)
    params = read_json(path("reports") / "experiments" / "tuning_b.json")["best"][f"{task}|{name}|{h}"]["params"]
    feats = _feature_list(data, family)
    start = long_start if family in ("long", "panel") else pd.Timestamp(get_config()["validation"]["train_start"])
    train = data[(data.index >= start) & data[ycol].notna()][feats + [ycol]]
    if family == "panel":
        frames = [train] + [df.loc[(df.index >= start) & df[ycol].notna(), feats + [ycol]]
                            for df in build_intl_frames(feats).values()]
        train = pd.concat(frames)
    adapter = ModelAdapter(base, task, params, seed=int(get_config()["project"]["seed"]),
                           n_jobs=int(get_config()["project"].get("model_n_jobs", 4))).fit(train[feats], train[ycol])
    return {"model": name, "adapter": adapter, "features": feats, "params": params, "n_train": int(len(train)),
            "train_end": str(data[data[ycol].notna()].index.max().date())}


def predict_part(part: dict, x: pd.DataFrame, task: str, data: pd.DataFrame | None = None) -> float:
    """Predicción de un componente de producción (estándar, bloque B o ronda 3) para una fila."""
    m = part["model"]
    from src.models import blockc, blockd
    if m in blockd.D_NAMES:
        return blockd.predict_d_part(part, x, task, lambda p, xx, t: predict_part(p, xx, t, data), data)
    if m in blockc.C_NAMES:
        return blockc.predict_c_part(part, x, task, lambda p, xx, t: predict_part(p, xx, t, data), data)
    if m == "zero":
        return 0.5 if task == "clf" else 0.0
    if m in ("hist_mean", "hist_mean_long"):
        return float(part["hist_mean_value"])
    if m == "combo":
        return float(np.mean([predict_part(c, x, task) for c in part["components"]]))
    if m == "shrink":
        b = predict_part(part["base"], x, task)
        s = float(np.mean([predict_part(c, x, task) for c in part["signals"]]))
        if task == "clf":
            return float(1 / (1 + np.exp(-(_logit(b) + part["w"] * (_logit(s) - _logit(b))))))
        return b + part["w"] * (s - b)
    return float(part["adapter"].predict(x[part["features"]])[0])
