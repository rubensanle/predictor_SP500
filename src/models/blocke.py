"""Ronda 5: investigación a 5, 20 y 60 sesiones (plan preregistrado en docs/ROUND5_PREREGISTRATION.md).

Dos protocolos con el mismo motor walk-forward (`run_walk_forward`, purgado + embargo):
  S (estándar): entrenamiento desde 1991, ajuste OOS 2000-2009, decisión 2010-2020, test 2021-hoy.
  L (largo)   : entrenamiento desde 1955, ajuste OOS 1975-1989, decisión 1990-2020, test 2021-hoy.

Etapas (restartables; cada una persiste en reports/experiments/round5_*.json y data/processed/backtest):
  r5_tune      : Optuna/rejilla en las ventanas de AJUSTE (hiperparámetros de finalistas y de la batería).
  r5_oos       : predicciones OOS de todos los finalistas, miembros de la batería y baselines del protocolo.
  r5_calibrate : calibración walk-forward de cada candidato; el método se elige en la ventana de ajuste.
  r5_mix       : mezcla bayesiana online de expertos (η y olvido elegidos en 2000-2009).
  r5_evaluate  : evaluación con la regla preregistrada (Holm entre finalistas) + diagnósticos.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd

from src.calibration.calibrators import EPS, walk_forward_calibrate
from src.evaluation.metrics import classification_metrics
from src.features.build import feature_columns
from src.features.catalog import catalog
from src.utils.config import get_config, get_model_config, path
from src.utils.io import read_json, read_parquet, utc_now_str, write_json, write_parquet
from src.utils.logging_setup import get_logger
from src.validation.splits import yearly_folds
from src.validation.walkforward import run_walk_forward

log = get_logger(__name__)
LIN = {"clf": "logistic", "reg": "linear"}
SEQ_CHANNELS = ("ret", "range", "vix", "y10", "term", "volume")
TUNE_FILE = "round5_tuning.json"
OOS_FILE = "round5_oos.parquet"


def rcfg() -> dict:
    return get_model_config()["round5"]


def prot(name: str) -> dict:
    return rcfg()["protocols"][name]


def exp_path(name: str):
    d = path("reports") / "experiments"
    d.mkdir(parents=True, exist_ok=True)
    return d / name


# ---------------------------------------------------------------------------------------------
# Columnas derivadas (interacciones y secuencias para la GRU). Solo información de t o anterior.
# ---------------------------------------------------------------------------------------------

def add_round5_columns(data: pd.DataFrame, with_seq: bool = True) -> pd.DataFrame:
    d = data.copy()
    d["ix_vol_trend"] = d["log_ewma_vol"] * d["dist_sma200"]
    if with_seq:
        ch = {"ret": d["ret_1d"], "range": d["range_1d"], "vix": np.log(d["vix_level"]).diff(),
              "y10": d["y10y"].diff(), "term": d["term_10y_3m"].diff(), "volume": d["volume_ratio_20"]}
        cols = {}
        for name, s in ch.items():
            for k in range(int(rcfg()["seq_lags"])):
                cols[f"seq_{name}_l{k}"] = s.shift(k)
        d = pd.concat([d, pd.DataFrame(cols, index=d.index)], axis=1)
    return d


def seq_features(data: pd.DataFrame) -> list[str]:
    return [c for c in data.columns if c.startswith("seq_")]


def _other_h_calendar(name: str, h: int) -> bool:
    fam = catalog().get(name)
    if fam is None:
        return False
    f = fam.family
    return f.startswith("calendar_w") and not (f == f"calendar_w{h}" or f == f"calendar_w{h}_fomc")


def rich_features(data: pd.DataFrame, h: int) -> list[str]:
    excl = set(rcfg()["rich_exclude_families"])
    cat = catalog()
    out = []
    for c in feature_columns(data):
        if c.startswith("seq_") or c == "ix_vol_trend":
            continue
        spec = cat.get(c)
        if spec is not None and spec.family in excl:
            continue
        if _other_h_calendar(c, h):
            continue
        if data[c].notna().any():
            out.append(c)
    return out


def long_features(data: pd.DataFrame, h: int) -> list[str]:
    """Variables utilizables en el protocolo L: con datos desde `long_feature_max_start` y < 5 % de huecos después."""
    t0 = pd.Timestamp(rcfg()["long_feature_max_start"])
    cat = catalog()
    out = []
    for c in rich_features(data, h):
        spec = cat.get(c)
        if spec is not None and spec.family.endswith("_fomc"):
            continue
        s = data[c]
        fv = s.first_valid_index()
        if fv is None or fv > t0:
            continue
        if s[(s.index >= t0) & (s.index <= "2020-12-31")].isna().mean() > 0.05:
            continue
        out.append(c)
    return out


# ---------------------------------------------------------------------------------------------
# Especificación de finalistas (preregistrada)
# ---------------------------------------------------------------------------------------------

def finalist_specs(h: int) -> dict[str, dict]:
    """Finalistas de los protocolos L. Variables fijadas a priori (ver documento de preregistro)."""
    cal = [f"tom_days_w{h}", f"preholiday_w{h}", f"novapr_frac_w{h}"]
    vt = ["log_ewma_vol", "dist_sma200", "ix_vol_trend", "reg_trend_up"]
    val = ["log_cape", "excess_cape_yield", "earnings_yield", "div_yield", "term_10y_3m", "default_spread"]
    struct = vt[:3] + cal + ["log_cape", "excess_cape_yield", "div_yield", "default_spread", "term_10y_3m",
                             "up_frac_60"]
    experts = ["reg_vol_tercile", "dist_sma200", "ret_20d", "mom_12_1", "up_frac_60", "term_10y_3m",
               "default_spread"]
    return {
        "r5_regime_rate": {"protocol": "L", "model": "cellrate", "features": ["reg_trend_vol"], "tasks": ["clf", "reg"]},
        "r5_voltrend": {"protocol": "L", "model": "linear", "features": vt, "tasks": ["clf", "reg"]},
        "r5_calendar": {"protocol": "L", "model": "linear", "features": cal, "tasks": ["clf", "reg"]},
        "r5_valuation": {"protocol": "L", "model": "linear", "features": val, "tasks": ["clf", "reg"]},
        "r5_struct": {"protocol": "L", "model": "linear", "features": struct, "tasks": ["clf", "reg"]},
        "r5_regime_experts": {"protocol": "L", "model": "regime_logit", "features": experts, "tasks": ["clf", "reg"]},
        "r5_long_gbm": {"protocol": "L", "model": "lightgbm", "features": "long", "tasks": ["clf", "reg"]},
    }


ZOO_MEMBERS = {"clf": ["enet", "spline", "rf", "extratrees", "xgboost", "lightgbm", "catboost", "mlp", "gru"],
               "reg": ["enet", "spline", "extratrees", "lightgbm", "catboost"]}


def zoo_features(data: pd.DataFrame, member: str, h: int) -> list[str]:
    return seq_features(data) if member == "gru" else rich_features(data, h)


def _model_name(spec_model: str, task: str) -> str:
    return LIN[task] if spec_model == "linear" else spec_model


# ---------------------------------------------------------------------------------------------
# Pérdidas y walk-forward por protocolo
# ---------------------------------------------------------------------------------------------

def _loss_vec(p, y, task):
    p, y = np.asarray(p, float), np.asarray(y, float)
    if task == "clf":
        p = np.clip(p, EPS, 1 - EPS)
        return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return (y - p) ** 2


def _loss(oos: pd.DataFrame, task: str, col: str = "pred") -> float:
    df = oos[oos["y"].notna() & oos[col].notna()]
    return float(np.mean(_loss_vec(df[col], df["y"], task))) if len(df) else np.nan


def folds_for(data: pd.DataFrame, protocol: str, tuning_only: bool):
    p = prot(protocol)
    return yearly_folds(data.index, p["oos_start"], p["tuning_end"] if tuning_only else None)


def wf(data, feats, h, task, model, params, protocol, tuning_only=False) -> pd.DataFrame:
    return run_walk_forward(data, feats, h, task, model, params, folds_for(data, protocol, tuning_only),
                            train_start=prot(protocol)["train_start"])


def hist_mean_oos(data: pd.DataFrame, h: int, task: str, protocol: str) -> pd.DataFrame:
    return wf(data, [], h, task, "hist_mean", {}, protocol)


# ---------------------------------------------------------------------------------------------
# Espacios de búsqueda (Optuna)
# ---------------------------------------------------------------------------------------------

def suggest(trial, model: str, task: str) -> dict:
    if model == "enet":
        if task == "clf":
            return {"C": trial.suggest_float("C", 1e-4, 1.0, log=True)}
        return {"alpha": trial.suggest_float("alpha", 1e-5, 1.0, log=True), "l1_ratio": trial.suggest_float("l1_ratio", 0, 1)}
    if model == "spline":
        k = {"n_knots": trial.suggest_int("n_knots", 3, 7)}
        if task == "clf":
            return {**k, "C": trial.suggest_float("C", 1e-7, 1e-1, log=True)}
        return {**k, "alpha": trial.suggest_float("alpha", 10.0, 1e9, log=True)}
    if model in ("rf", "extratrees"):
        return {"n_estimators": 300, "max_depth": trial.suggest_int("max_depth", 2, 8),
                "min_samples_leaf": trial.suggest_int("min_samples_leaf", 50, 2500, log=True),
                "max_features": trial.suggest_float("max_features", 0.05, 0.5)}
    if model == "xgboost":
        return {"learning_rate": 0.03, "tree_method": "hist", "max_depth": trial.suggest_int("max_depth", 1, 4),
                "n_estimators": trial.suggest_int("n_estimators", 50, 600, log=True),
                "min_child_weight": trial.suggest_float("min_child_weight", 10, 2000, log=True),
                "subsample": trial.suggest_float("subsample", 0.5, 0.9),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.2, 0.9),
                "reg_lambda": trial.suggest_float("reg_lambda", 0.1, 100, log=True)}
    if model == "lightgbm":
        return {"learning_rate": 0.03, "subsample_freq": 1, "num_leaves": trial.suggest_int("num_leaves", 2, 16),
                "n_estimators": trial.suggest_int("n_estimators", 50, 600, log=True),
                "min_child_samples": trial.suggest_int("min_child_samples", 50, 2500, log=True),
                "subsample": trial.suggest_float("subsample", 0.5, 0.9),
                "colsample_bytree": trial.suggest_float("colsample_bytree", 0.2, 0.9),
                "reg_lambda": trial.suggest_float("reg_lambda", 0.1, 100, log=True)}
    if model == "catboost":
        return {"depth": trial.suggest_int("depth", 1, 6),
                "iterations": trial.suggest_int("iterations", 20, 800, log=True),
                "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.1, log=True),
                "l2_leaf_reg": trial.suggest_float("l2_leaf_reg", 1, 1e4, log=True),
                "rsm": trial.suggest_float("rsm", 0.2, 1.0)}
    if model == "mlp":
        hid = trial.suggest_categorical("hidden", ["16", "32", "32-16"])
        return {"hidden": [int(x) for x in hid.split("-")], "alpha": trial.suggest_float("alpha", 1e-2, 1000, log=True),
                "learning_rate_init": trial.suggest_float("learning_rate_init", 1e-4, 3e-3, log=True), "max_iter": 150}
    if model == "gru":
        return {"hidden": trial.suggest_int("hidden", 8, 32, log=True),
                "lr": trial.suggest_float("lr", 1e-4, 1e-2, log=True),
                "weight_decay": trial.suggest_float("weight_decay", 1e-4, 1e-1, log=True),
                "epochs": trial.suggest_int("epochs", 4, 16), "dropout": trial.suggest_float("dropout", 0.0, 0.5)}
    raise ValueError(model)


# Enmienda 1 del preregistro: primer ensayo de Optuna en la esquina de máxima regularización de cada espacio.
STRONG_REG = {
    "enet": {"reg": {"alpha": 1.0, "l1_ratio": 1.0}},
    "spline": {"clf": {"n_knots": 3, "C": 1e-7}, "reg": {"n_knots": 3, "alpha": 1e9}},
    "rf": {"clf": {"max_depth": 2, "min_samples_leaf": 2500, "max_features": 0.05},
           "reg": {"max_depth": 2, "min_samples_leaf": 2500, "max_features": 0.05}},
    "extratrees": {"clf": {"max_depth": 2, "min_samples_leaf": 2500, "max_features": 0.05},
                   "reg": {"max_depth": 2, "min_samples_leaf": 2500, "max_features": 0.05}},
    "xgboost": {"clf": {"max_depth": 1, "n_estimators": 50, "min_child_weight": 2000, "subsample": 0.5,
                        "colsample_bytree": 0.2, "reg_lambda": 100}},
    "lightgbm": {"clf": {"num_leaves": 2, "n_estimators": 50, "min_child_samples": 2500, "subsample": 0.5,
                         "colsample_bytree": 0.2, "reg_lambda": 100},
                 "reg": {"num_leaves": 2, "n_estimators": 50, "min_child_samples": 2500, "subsample": 0.5,
                         "colsample_bytree": 0.2, "reg_lambda": 100}},
    "catboost": {"clf": {"depth": 1, "iterations": 20, "learning_rate": 0.01, "l2_leaf_reg": 1e4, "rsm": 0.2},
                 "reg": {"depth": 1, "iterations": 20, "learning_rate": 0.01, "l2_leaf_reg": 1e4, "rsm": 0.2}},
    "mlp": {"clf": {"hidden": "16", "alpha": 1000, "learning_rate_init": 1e-3}},
    "gru": {"clf": {"hidden": 8, "lr": 1e-4, "weight_decay": 0.1, "epochs": 4, "dropout": 0.5}},
}


def optuna_search(data, feats, h, task, model, protocol, n_trials) -> dict:
    import optuna
    optuna.logging.set_verbosity(optuna.logging.WARNING)
    sampler = optuna.samplers.TPESampler(seed=int(rcfg()["optuna_seed"]), n_startup_trials=max(4, n_trials // 3))
    study = optuna.create_study(direction="minimize", sampler=sampler)
    if model in STRONG_REG and STRONG_REG[model].get(task) is not None:
        study.enqueue_trial(STRONG_REG[model][task])

    def objective(trial):
        params = suggest(trial, model, task)
        return _loss(wf(data, feats, h, task, model, params, protocol, tuning_only=True), task)

    study.optimize(objective, n_trials=n_trials, gc_after_trial=True)
    best = study.best_trial
    params = suggest(optuna.trial.FixedTrial(best.params), model, task)
    return {"params": params, "tuning_loss": float(best.value), "n_trials": n_trials,
            "trials": [{"params": t.params, "loss": t.value} for t in study.trials]}


def grid_search(data, feats, h, task, model, protocol, grid: list[dict]) -> dict:
    scores = [(_loss(wf(data, feats, h, task, model, g, protocol, tuning_only=True), task), g) for g in grid]
    sc, g = min(scores, key=lambda x: np.inf if np.isnan(x[0]) else x[0])
    return {"params": g, "tuning_loss": sc, "grid": [{"params": p, "loss": s} for s, p in scores]}


def linear_grid(task: str) -> list[dict]:
    c = rcfg()
    return [{"C": v} for v in c["linear_C_grid"]] if task == "clf" else [{"alpha": v} for v in c["linear_alpha_grid"]]


def _resolve_feats(data, spec_feats, h, protocol):
    if spec_feats == "long":
        return long_features(data, h)
    if spec_feats == "rich":
        return rich_features(data, h)
    return [f for f in spec_feats if f in data.columns]


# ---------------------------------------------------------------------------------------------
# Etapa r5_tune
# ---------------------------------------------------------------------------------------------

def stage_tune(data: pd.DataFrame, only: list[str] | None = None) -> dict:
    """Hiperparámetros de todos los candidatos en las ventanas de AJUSTE. Restartable por clave."""
    out = read_json(exp_path(TUNE_FILE), {"generated_at_utc": utc_now_str(), "best": {}})
    best = out["best"]
    c = rcfg()

    def save(key, res):
        cur = read_json(exp_path(TUNE_FILE), {"generated_at_utc": out["generated_at_utc"], "best": {}})
        cur["best"][key] = res
        cur["updated_at_utc"] = utc_now_str()
        write_json(cur, exp_path(TUNE_FILE))

    for h in c["horizons"]:
        for task in ("clf", "reg"):
            # Baselines lineales con las mismas variables (protocolos L y S).
            jobs = [(f"{task}|r5_logistic_long|{h}", "L", LIN[task], "long", "grid", linear_grid(task)),
                    (f"{task}|r5_logistic_rich|{h}", "S", LIN[task], "rich", "grid", linear_grid(task))]
            for name, spec in finalist_specs(h).items():
                if task not in spec["tasks"]:
                    continue
                model = _model_name(spec["model"], task)
                if model == "cellrate":
                    grid = [{"k": k} for k in c["regime_rate_k_grid"]]
                    jobs.append((f"{task}|{name}|{h}", "L", model, spec["features"], "grid", grid))
                elif model == "lightgbm":
                    jobs.append((f"{task}|{name}|{h}", "L", model, "long", "optuna", int(c["long_gbm_trials"])))
                else:
                    jobs.append((f"{task}|{name}|{h}", "L", model, spec["features"], "grid", linear_grid(task)))
            for member in ZOO_MEMBERS[task]:
                n = int(c["optuna_trials"][task][member])
                jobs.append((f"{task}|zoo_{member}|{h}", "S", member, "seq" if member == "gru" else "rich", "optuna", n))
            for key, protocol, model, feats, kind, arg in jobs:
                if only and not any(o in key for o in only):
                    continue
                if key in best:
                    continue
                t0 = time.time()
                fl = seq_features(data) if feats == "seq" else _resolve_feats(data, feats, h, protocol)
                res = (grid_search(data, fl, h, task, model, protocol, arg) if kind == "grid"
                       else optuna_search(data, fl, h, task, model, protocol, arg))
                res.update({"protocol": protocol, "model": model, "n_features": len(fl),
                            "features": fl if len(fl) <= 40 else f"{feats} ({len(fl)})",
                            "elapsed_s": round(time.time() - t0, 1)})
                best[key] = res
                log.info("r5_tune %-34s loss=%.6f (%.0fs) %s", key, res["tuning_loss"], res["elapsed_s"],
                         {k: (round(v, 5) if isinstance(v, float) else v) for k, v in res["params"].items()})
                save(key, res)
    return out


def tuned(key: str) -> dict:
    t = read_json(exp_path(TUNE_FILE))
    if t is None or key not in t["best"]:
        raise KeyError(f"Falta el ajuste de {key}: ejecute la etapa r5_tune")
    return t["best"][key]


# ---------------------------------------------------------------------------------------------
# Etapa r5_oos: predicciones walk-forward completas
# ---------------------------------------------------------------------------------------------

def candidate_table(h: int, task: str) -> list[dict]:
    """Lista de candidatos (finalistas, miembros de la batería y baselines) con su protocolo y papel."""
    rows = [{"name": "r5_hist_mean_long", "protocol": "L", "model": "hist_mean", "role": "baseline"},
            {"name": "r5_logistic_long", "protocol": "L", "model": LIN[task], "role": "baseline", "feats": "long"},
            {"name": "r5_logistic_rich", "protocol": "S", "model": LIN[task], "role": "baseline", "feats": "rich"}]
    for name, spec in finalist_specs(h).items():
        if task in spec["tasks"]:
            rows.append({"name": name, "protocol": "L", "model": _model_name(spec["model"], task), "role": "finalist",
                         "feats": spec["features"]})
    for m in ZOO_MEMBERS[task]:
        rows.append({"name": f"zoo_{m}", "protocol": "S", "model": m, "role": "zoo_member",
                     "feats": "seq" if m == "gru" else "rich"})
    return rows


def stage_oos(data: pd.DataFrame, only: list[str] | None = None, skip_untuned: bool = False,
              exclude: list[str] | None = None) -> pd.DataFrame:
    """Predicciones walk-forward completas de cada candidato ajustado. Restartable por (nombre, h, tarea).
    `skip_untuned` permite adelantar candidatos mientras r5_tune sigue en marcha."""
    p = path("data_processed") / "backtest" / OOS_FILE
    existing = read_parquet(p) if p.exists() else pd.DataFrame()
    done = set(map(tuple, existing[["name", "horizon", "task"]].drop_duplicates().values)) if len(existing) else set()
    parts = [existing] if len(existing) else []
    for h in rcfg()["horizons"]:
        for task in ("clf", "reg"):
            for c in candidate_table(h, task):
                key = (c["name"], h, task)
                if key in done or (only and not any(o in c["name"] for o in only)):
                    continue
                if exclude and any(e in c["name"] for e in exclude):
                    continue
                if skip_untuned and c["model"] != "hist_mean":
                    t = read_json(exp_path(TUNE_FILE), {"best": {}})
                    if f"{task}|{c['name']}|{h}" not in t["best"]:
                        continue
                t0 = time.time()
                if c["model"] == "hist_mean":
                    o = hist_mean_oos(data, h, task, c["protocol"])
                    params, feats = {}, []
                else:
                    tk = f"{task}|{c['name']}|{h}"
                    t = tuned(tk)
                    params = t["params"]
                    feats = seq_features(data) if c["feats"] == "seq" else _resolve_feats(data, c["feats"], h,
                                                                                          c["protocol"])
                    o = wf(data, feats, h, task, c["model"], params, c["protocol"])
                o = o.reset_index()[["date", "pred", "y", "end_date", "fold"]]
                o["name"], o["horizon"], o["task"], o["protocol"], o["role"] = c["name"], h, task, c["protocol"], c["role"]
                parts.append(o)
                log.info("r5_oos h=%d %s %-22s n=%d (%.0fs)", h, task, c["name"], len(o), time.time() - t0)
                write_parquet(pd.concat(parts, ignore_index=True), p)
    out = pd.concat(parts, ignore_index=True)
    write_parquet(out, p)
    return out


def load_r5_oos() -> pd.DataFrame:
    df = read_parquet(path("data_processed") / "backtest" / OOS_FILE)
    df["date"] = pd.to_datetime(df["date"])
    return df


# ---------------------------------------------------------------------------------------------
# Batería promediada (r5_zoo), mezcla online (r5_mix) y calibración
# ---------------------------------------------------------------------------------------------

def zoo_average(oos: pd.DataFrame, h: int, task: str) -> pd.DataFrame:
    df = oos[(oos["horizon"] == h) & (oos["task"] == task) & (oos["role"] == "zoo_member")]
    piv = df.pivot_table(index="date", columns="name", values="pred")
    piv = piv.dropna()
    meta = df.drop_duplicates("date").set_index("date")[["y", "end_date", "fold"]].reindex(piv.index)
    return pd.DataFrame({"date": piv.index, "pred": piv.mean(axis=1).values, "y": meta["y"].values,
                         "end_date": meta["end_date"].values, "fold": meta["fold"].values})


def online_mixture(preds: pd.DataFrame, y: pd.Series, end_date: pd.Series, task: str, h: int, eta_h: float,
                   half_life: float, prior_base: float, base_col: str) -> tuple[pd.Series, pd.DataFrame]:
    """Mezcla bayesiana online (pool lineal) con objetivos que vencen con retraso.

    log w_i(t) = log prior_i + (η_h / h) · Σ_{s: end_s ≤ t} λ^(edad) · log-verosimilitud_i(s)
    - clf: log-verosimilitud = log p_i(y_s); reg: -(y_s - ŷ_i)² / (2 σ²), σ² = varianza de los errores del baseline.
    - λ = 0,5^(1/half_life) por observación vencida (half_life = 0 ⇒ sin olvido).
    Solo se usan resultados ya conocidos en t (end_date ≤ t): no hay información futura.
    """
    cols = list(preds.columns)
    n_exp = len(cols)
    prior = np.full(n_exp, (1 - prior_base) / max(n_exp - 1, 1))
    prior[cols.index(base_col)] = prior_base
    logp = np.log(prior)
    P = preds.values.astype(float)
    yv = y.values.astype(float)
    ends = pd.DatetimeIndex(end_date.values)
    dates = preds.index
    if task == "clf":
        Pc = np.clip(P, EPS, 1 - EPS)
        ll = yv[:, None] * np.log(Pc) + (1 - yv[:, None]) * np.log(1 - Pc)
    else:
        base_err = (yv - P[:, cols.index(base_col)])
        ll = None
    order = np.argsort(ends.values)  # orden de vencimiento
    lam = 0.5 ** (1 / half_life) if half_life and half_life > 0 else 1.0
    acc = np.zeros(n_exp)
    ptr = 0
    out = np.empty(len(dates))
    weights = np.empty((len(dates), n_exp))
    sq_sum, sq_n = 0.0, 0
    for i, t in enumerate(dates):
        while ptr < len(order) and ends[order[ptr]] <= t:
            j = order[ptr]
            if not np.isnan(yv[j]):
                if task == "clf":
                    contrib = ll[j]
                else:
                    sq_sum += base_err[j] ** 2
                    sq_n += 1
                    s2 = max(sq_sum / sq_n, 1e-8)
                    contrib = -(yv[j] - P[j]) ** 2 / (2 * s2)
                acc = lam * acc + contrib
            ptr += 1
        lw = logp + (eta_h / h) * acc
        w = np.exp(lw - lw.max())
        w /= w.sum()
        weights[i] = w
        out[i] = float(np.dot(w, P[i]))
    return pd.Series(out, index=dates), pd.DataFrame(weights, index=dates, columns=cols)


def mix_experts(oos: pd.DataFrame, existing_long: pd.DataFrame, h: int, task: str) -> pd.DataFrame:
    """Expertos de la mezcla: baseline histórico, logística actual y todos los candidatos de la ronda 5."""
    df = oos[(oos["horizon"] == h) & (oos["task"] == task) & (oos["role"] != "baseline")]
    piv = df.pivot_table(index="date", columns="name", values="pred")
    ex = existing_long[(existing_long["horizon"] == h) & (existing_long["task"] == task)]
    base = ex[ex["model"].isin(["hist_mean", LIN[task]])].pivot_table(index="date", columns="model", values="pred")
    piv = piv.join(base, how="inner").dropna()
    return piv


def stage_calibrate_and_mix(data: pd.DataFrame) -> pd.DataFrame:
    """Construye r5_zoo y r5_mix, y calibra (clf) todos los candidatos con el método elegido en el ajuste."""
    from src.evaluation import compare as cmp
    oos = load_r5_oos()
    oos = oos[~oos["name"].isin(["r5_zoo", "r5_mix"])]
    existing = cmp.load_oos()
    c = rcfg()
    parts, choice = [oos], {}
    mix_meta = {}
    for h in c["horizons"]:
        for task in ("clf", "reg"):
            z = zoo_average(oos, h, task)
            z["name"], z["horizon"], z["task"], z["protocol"], z["role"] = "r5_zoo", h, task, "S", "finalist"
            parts.append(z)
            ex = mix_experts(pd.concat([oos, z], ignore_index=True), existing, h, task)
            meta = existing[(existing["horizon"] == h) & (existing["task"] == task) &
                            (existing["model"] == "hist_mean")].set_index("date")
            y, end = meta["y"].reindex(ex.index), meta["end_date"].reindex(ex.index)
            S = prot("S")
            tune_mask = (ex.index >= S["oos_start"]) & (ex.index <= S["tuning_end"])
            best = None
            grid_res = []
            for eta_h in c["mix"]["eta_h_grid"]:
                for hl in c["mix"]["half_life_grid"]:
                    pm, _ = online_mixture(ex, y, end, task, h, eta_h, hl, c["mix"]["prior_base"], "hist_mean")
                    m = tune_mask & y.notna().values
                    sc = float(np.mean(_loss_vec(pm[m], y[m], task)))
                    grid_res.append({"eta_h": eta_h, "half_life": hl, "tuning_loss": sc})
                    if best is None or sc < best[0]:
                        best = (sc, eta_h, hl, pm)
            sc, eta_h, hl, pm = best
            _, w = online_mixture(ex, y, end, task, h, eta_h, hl, c["mix"]["prior_base"], "hist_mean")
            mix_meta[f"{task}|{h}"] = {"eta_h": eta_h, "half_life": hl, "tuning_loss": sc, "grid": grid_res,
                                       "experts": list(ex.columns),
                                       "final_weights": {k: round(float(v), 4) for k, v in w.iloc[-1].items()},
                                       "mean_weights_decision": {k: round(float(v), 4) for k, v in w[
                                           (w.index >= S["decision_start"]) & (w.index <= S["decision_end"])].mean().items()}}
            mx = pd.DataFrame({"date": ex.index, "pred": pm.values, "y": y.values, "end_date": end.values,
                               "fold": [str(d.year) for d in ex.index]})
            mx["name"], mx["horizon"], mx["task"], mx["protocol"], mx["role"] = "r5_mix", h, task, "S", "finalist"
            parts.append(mx)
            log.info("r5_mix h=%d %s η·h=%s half_life=%s tuning=%.6f", h, task, eta_h, hl, sc)
    allp = pd.concat(parts, ignore_index=True)
    # Calibración walk-forward (solo clf). Método elegido por log loss en la ventana de AJUSTE del protocolo.
    methods = c["calibration_methods"]
    min_s = int(get_config()["calibration"]["min_samples"])
    out = []
    for (name, h, task), g in allp.groupby(["name", "horizon", "task"]):
        g = g.sort_values("date").set_index("date")
        if task == "clf" and not name.startswith("r5_hist_mean"):
            prot_ = prot(g["protocol"].iloc[0])
            tmask = (g.index >= prot_["oos_start"]) & (g.index <= prot_["tuning_end"]) & g["y"].notna()
            scores = {}
            for mth in methods:
                g[f"pred_{mth}"] = walk_forward_calibrate(g, mth, min_s)
                scores[mth] = float(np.mean(_loss_vec(g.loc[tmask, f"pred_{mth}"], g.loc[tmask, "y"], "clf")))
            sel = min(scores, key=scores.get)
            g["pred_cal"] = g[f"pred_{sel}"]
            choice[f"{name}|{h}"] = {"method": sel, "tuning_losses": scores}
        else:
            g["pred_cal"] = g["pred"]
        out.append(g.reset_index())
    res = pd.concat(out, ignore_index=True)
    write_parquet(res, path("data_processed") / "backtest" / "round5_final.parquet")
    write_json({"generated_at_utc": utc_now_str(), "calibration_choice": choice, "mix": mix_meta},
               exp_path("round5_calibration_mix.json"))
    return res


# ---------------------------------------------------------------------------------------------
# Etapa r5_evaluate: regla de decisión preregistrada + diagnósticos
# ---------------------------------------------------------------------------------------------

def _existing_series(existing: pd.DataFrame, h: int, task: str, model: str, calib: str = "none") -> pd.DataFrame:
    df = existing[(existing["horizon"] == h) & (existing["task"] == task) & (existing["model"] == model)]
    col = f"pred_{calib}" if task == "clf" and f"pred_{calib}" in df else "pred"
    return df.set_index("date")[[col, "y"]].rename(columns={col: "pred"})


def _r5_series(final: pd.DataFrame, name: str, h: int, task: str) -> pd.DataFrame:
    df = final[(final["name"] == name) & (final["horizon"] == h) & (final["task"] == task)]
    return df.set_index("date")[["pred_cal", "y"]].rename(columns={"pred_cal": "pred"})


def baseline_series(final: pd.DataFrame, existing: pd.DataFrame, h: int, task: str, protocol: str) -> dict:
    zero = 0.5 if task == "clf" else 0.0
    out = {}
    if protocol == "L":
        out["r5_hist_mean_long"] = _r5_series(final, "r5_hist_mean_long", h, task)
        out["r5_logistic_long"] = _r5_series(final, "r5_logistic_long", h, task)
    else:
        out["hist_mean"] = _existing_series(existing, h, task, "hist_mean")
        lin = LIN[task]
        for cal in (["none", "sigmoid", "isotonic"] if task == "clf" else ["none"]):
            out[lin if cal == "none" else f"{lin}+{cal}"] = _existing_series(existing, h, task, lin, cal)
        out["r5_logistic_rich"] = _r5_series(final, "r5_logistic_rich", h, task)
    any_s = next(iter(out.values()))
    out["zero"] = pd.DataFrame({"pred": zero, "y": any_s["y"]}, index=any_s.index)
    return out


def production_series(existing: pd.DataFrame, h: int, task: str) -> tuple[str, pd.DataFrame]:
    sel = read_json(path("models") / "selection.json")["selection"][str(h)]
    cand = sel["clf_candidate"] if task == "clf" else sel["reg_model"]
    model, calib = (cand.split("+") + ["none"])[:2]
    return cand, _existing_series(existing, h, task, model, calib)


def _align(series: dict[str, pd.DataFrame], a, b) -> pd.DataFrame:
    frames = {k: v["pred"] for k, v in series.items()}
    y = next(iter(series.values()))["y"]
    df = pd.DataFrame(frames)
    df["y"] = y.reindex(df.index)
    df = df[(df.index >= pd.Timestamp(a)) & (df.index <= pd.Timestamp(b))] if b else df[df.index >= pd.Timestamp(a)]
    return df.dropna()


def diag_clf(p: np.ndarray, y: np.ndarray, h: int, base_p: np.ndarray, n_boot: int = 200) -> dict:
    from sklearn.metrics import roc_auc_score

    from src.evaluation.metrics import (brier_decomposition, calibration_slope_intercept, evidence_table,
                                        expected_calibration_error, threshold_metrics)
    from src.evaluation.stats_tests import block_bootstrap_ci
    m = classification_metrics(p, y)
    block = max(20, 2 * h)
    yi = y.astype(int)
    pc = np.clip(p, EPS, 1 - EPS)
    out = {**m, **brier_decomposition(pc, y), **calibration_slope_intercept(pc, y),
           "pred_std": float(np.std(p)), "pred_p05": float(np.quantile(p, 0.05)), "pred_p95": float(np.quantile(p, 0.95)),
           "at_0.5": threshold_metrics(p, y, 0.5), "at_base_rate": threshold_metrics(p, y, base_p),
           "auc_ci": block_bootstrap_ci(lambda i: roc_auc_score(yi[i], p[i]) if len(np.unique(yi[i])) == 2 and
                                        np.unique(p[i]).size > 1 else 0.5, len(y), block, n_boot),
           "ece_ci": block_bootstrap_ci(lambda i: expected_calibration_error(pc[i], y[i]), len(y), block, n_boot),
           "evidence": evidence_table(p, y, h, np.array([0, 0.4, 0.5, 0.55, 0.6, 0.65, 0.7, 0.8, 1.0])).to_dict("records")}
    return out


def diag_reg(pred: np.ndarray, y: np.ndarray, hist: np.ndarray, h: int) -> dict:
    from src.evaluation.metrics import regression_metrics
    from src.evaluation.stats_tests import clark_west
    out = regression_metrics(pred, y, hist)
    out["cw_p_vs_hist"] = clark_west(y, hist, pred, h)["p_value"]
    return out


def _per_year(df: pd.DataFrame, col: str, ref: str, task: str) -> dict:
    yrs = {}
    for yr, g in df.groupby(df.index.year):
        d = float(np.mean(_loss_vec(g[col], g["y"], task)) - np.mean(_loss_vec(g[ref], g["y"], task)))
        yrs[int(yr)] = d
    v = np.array(list(yrs.values()))
    return {"by_year": yrs, "frac_years_better": float(np.mean(v < 0)) if len(v) else np.nan,
            "worst_year_delta": float(v.max()) if len(v) else np.nan}


def stage_evaluate() -> dict:
    from src.evaluation import compare as cmp
    from src.evaluation.stats_tests import diebold_mariano
    final = read_parquet(path("data_processed") / "backtest" / "round5_final.parquet")
    final["date"] = pd.to_datetime(final["date"])
    existing = cmp.load_oos()
    c = rcfg()
    max_p = float(c["decision_max_pvalue"])
    S = prot("S")
    res = {"generated_at_utc": utc_now_str(), "rule": (
        "Un finalista sustituye a la producción si (1) mejora al mejor baseline en SU ventana de decisión, "
        f"(2) p DM ajustado por Holm entre finalistas < {max_p} y (3) no empeora a la producción actual en 2010-2020"),
        "calibration_mix": read_json(exp_path("round5_calibration_mix.json"), {}), "horizons": {}}
    for h in c["horizons"]:
        hres = {}
        for task in ("clf", "reg"):
            fin_names = sorted(final[(final["horizon"] == h) & (final["task"] == task) &
                                     (final["role"] == "finalist")]["name"].unique())
            prod_name, prod = production_series(existing, h, task)
            rows, pvals = {}, {}
            for name in fin_names:
                protocol = final[(final["name"] == name)]["protocol"].iloc[0]
                pp = prot(protocol)
                bases = baseline_series(final, existing, h, task, protocol)
                ser = {name: _r5_series(final, name, h, task), **bases}
                dec = _align(ser, pp["decision_start"], pp["decision_end"])
                y = dec["y"].values
                bl = {k: float(np.mean(_loss_vec(dec[k], y, task))) for k in bases}
                ref = min(bl, key=bl.get)
                lf, lr = _loss_vec(dec[name], y, task), _loss_vec(dec[ref], y, task)
                dm = diebold_mariano(lf, lr, h)
                pvals[name] = dm["p_value"]
                # Condición 3: ventana común 2010-2020 frente a la producción actual.
                common = _align({name: ser[name], "prod": prod}, S["decision_start"], S["decision_end"])
                l_f_c = float(np.mean(_loss_vec(common[name], common["y"], task)))
                l_p_c = float(np.mean(_loss_vec(common["prod"], common["y"], task)))
                test = _align(ser, c["test_start"], None)
                lt_f = _loss_vec(test[name], test["y"].values, task)
                lt_r = _loss_vec(test[ref], test["y"].values, task)
                dmt = diebold_mariano(lt_f, lt_r, h)
                hist_col = "r5_hist_mean_long" if protocol == "L" else "hist_mean"
                row = {"protocol": protocol, "decision_window": [str(dec.index.min().date()), str(dec.index.max().date())],
                       "n": int(len(dec)), "n_eff": int(len(dec) // h), "best_baseline": ref, "baseline_losses": bl,
                       "loss": float(lf.mean()), "ref_loss": float(lr.mean()),
                       "pct_delta": float(100 * (lf.mean() / lr.mean() - 1)), "dm_p": dm["p_value"],
                       "vs_production_2010_2020": {"production": prod_name, "loss": l_f_c, "prod_loss": l_p_c,
                                                   "pct_delta": float(100 * (l_f_c / l_p_c - 1))},
                       "test": {"n": int(len(test)), "loss": float(lt_f.mean()), "ref_loss": float(lt_r.mean()),
                                "pct_delta": float(100 * (lt_f.mean() / lt_r.mean() - 1)), "dm_p": dmt["p_value"]},
                       "stability_decision": _per_year(dec, name, ref, task)}
                if task == "clf":
                    row["diag_decision"] = diag_clf(dec[name].values, y, h, dec[hist_col].values)
                    row["diag_test"] = diag_clf(test[name].values, test["y"].values, h, test[hist_col].values)
                    row["calibration"] = res["calibration_mix"].get("calibration_choice", {}).get(f"{name}|{h}", {})
                else:
                    row["diag_decision"] = diag_reg(dec[name].values, y, dec[hist_col].values, h)
                    row["diag_test"] = diag_reg(test[name].values, test["y"].values, test[hist_col].values, h)
                rows[name] = row
            adj = cmp.holm_adjusted(pvals)
            winners = []
            for name, row in rows.items():
                row["dm_p_holm"] = adj[name]
                row["cond1_improves"] = row["pct_delta"] < 0
                row["cond2_significant"] = adj[name] < max_p
                row["cond3_not_worse_than_production"] = row["vs_production_2010_2020"]["pct_delta"] <= 0
                row["adopt"] = bool(row["cond1_improves"] and row["cond2_significant"] and
                                    row["cond3_not_worse_than_production"])
                if row["adopt"]:
                    winners.append(name)
            best = min(winners, key=lambda k: rows[k]["loss"] / rows[k]["ref_loss"]) if winners else None
            hres[task] = {"finalists": rows, "n_finalists": len(rows), "selected": best, "production_now": prod_name,
                          "global_holm_2010_2020": _global_holm(existing, final, h, task, fin_names)}
            log.info("r5_evaluate h=%d %s -> %s | %s", h, task, best,
                     {k: (round(r["pct_delta"], 2), round(r["dm_p_holm"], 3)) for k, r in rows.items()})
        hres["enriched_baselines"] = {t: _enriched_baselines(final, existing, h, t) for t in ("clf", "reg")}
        hres["zoo_members"] = _zoo_member_diag(final, existing, h)
        hres["baseline_diag"] = _baseline_diag(final, existing, h)
        res["horizons"][str(h)] = hres
    res["power"] = _power_table()
    write_json(res, exp_path("round5_evaluation.json"))
    from src.evaluation.reliability import build_reliability_summary
    from src.models.experiments import load_dataset
    build_reliability_summary(load_dataset())
    from src.evaluation.round5_report import build_round5_report
    build_round5_report()
    return res


def _global_holm(existing, final, h, task, fin_names) -> dict:
    """Transparencia: Holm sobre TODOS los candidatos (rondas 1-5) en la ventana común 2010-2020."""
    from src.evaluation import compare as cmp
    from src.evaluation.stats_tests import diebold_mariano
    S = prot("S")
    w = cmp.wide(existing, h, task, pd.Timestamp(S["decision_start"]), pd.Timestamp(S["decision_end"]))
    for n in fin_names:
        w[n] = _r5_series(final, n, h, task)["pred"].reindex(w.index)
    w = w.dropna()
    y = w["y"].values
    cands = [c for c in w.columns if c not in ("y", "end_date", "fold")]
    loss = {c_: _loss_vec(w[c_].values, y, task) for c_ in cands}
    base = [c_ for c_ in cands if cmp.is_baseline(c_)]
    ref = min(base, key=lambda k: loss[k].mean())
    pv = {c_: diebold_mariano(loss[c_], loss[ref], h)["p_value"] for c_ in cands if not cmp.is_baseline(c_)}
    adj = cmp.holm_adjusted(pv)
    return {"reference": ref, "n_candidates": len(pv),
            "round5": {n: {"pct_delta": float(100 * (loss[n].mean() / loss[ref].mean() - 1)), "p": pv[n],
                           "p_holm_global": adj[n]} for n in fin_names if n in pv}}


def rcfg_calibration(name: str, h: int) -> str | None:
    cm = read_json(exp_path("round5_calibration_mix.json"), {}).get("calibration_choice", {})
    return cm.get(f"{name}|{h}", {}).get("method")


def _zoo_member_diag(final, existing, h) -> dict:
    """Diagnóstico (no elegible): cada miembro de la batería frente a la frecuencia histórica, ventana S."""
    out = {}
    S = prot("S")
    for task in ("clf", "reg"):
        hm = _existing_series(existing, h, task, "hist_mean")
        names = sorted(final[(final["horizon"] == h) & (final["task"] == task) &
                             (final["role"].isin(["zoo_member", "finalist"]))]["name"].unique())
        d = {}
        for n in names:
            df = _align({n: _r5_series(final, n, h, task), "hist_mean": hm}, S["decision_start"], S["decision_end"])
            lt = _align({n: _r5_series(final, n, h, task), "hist_mean": hm}, rcfg()["test_start"], None)
            a = float(np.mean(_loss_vec(df[n], df["y"], task)))
            b = float(np.mean(_loss_vec(df["hist_mean"], df["y"], task)))
            at = float(np.mean(_loss_vec(lt[n], lt["y"], task)))
            bt = float(np.mean(_loss_vec(lt["hist_mean"], lt["y"], task)))
            item = {"pct_vs_hist_2010_2020": 100 * (a / b - 1), "pct_vs_hist_test": 100 * (at / bt - 1)}
            if task == "clf":
                from sklearn.metrics import roc_auc_score
                item["auc_2010_2020"] = float(roc_auc_score(df["y"].astype(int), df[n]))
                item["auc_test"] = float(roc_auc_score(lt["y"].astype(int), lt[n]))
                # Transparencia: la misma comparación con la predicción SIN calibrar (la calibración se eligió en la
                # ventana de ajuste y puede empeorar fuera de ella).
                g = final[(final["name"] == n) & (final["horizon"] == h) & (final["task"] == task)]
                raw = g.set_index("date")[["pred", "y"]]
                rdf = _align({n: raw, "hist_mean": hm}, S["decision_start"], S["decision_end"])
                rlt = _align({n: raw, "hist_mean": hm}, rcfg()["test_start"], None)
                item["calibration"] = rcfg_calibration(n, h)
                item["raw_pct_vs_hist_2010_2020"] = 100 * (float(np.mean(_loss_vec(rdf[n], rdf["y"], task))) /
                                                          float(np.mean(_loss_vec(rdf["hist_mean"], rdf["y"], task))) - 1)
                item["raw_pct_vs_hist_test"] = 100 * (float(np.mean(_loss_vec(rlt[n], rlt["y"], task))) /
                                                      float(np.mean(_loss_vec(rlt["hist_mean"], rlt["y"], task))) - 1)
            d[n] = item
        out[task] = d
    return out


def _baseline_diag(final, existing, h) -> dict:
    """Fiabilidad de la elección de producción actual (dirección) en 2010-2020 y en el test."""
    S = prot("S")
    prod_name, prod = production_series(existing, h, "clf")
    hm = _existing_series(existing, h, "clf", "hist_mean")
    out = {"production": prod_name}
    for wname, (a, b) in (("decision_2010_2020", (S["decision_start"], S["decision_end"])),
                          ("test", (rcfg()["test_start"], None))):
        df = _align({"prod": prod, "hist_mean": hm}, a, b)
        out[wname] = diag_clf(df["prod"].values, df["y"].values, h, df["hist_mean"].values)
    return out


def _power_table() -> dict:
    """Observaciones independientes y mejora mínima detectable aproximada por ventana (escala del log loss)."""
    out = {}
    for name, (a, b) in {"S_decision": (prot("S")["decision_start"], prot("S")["decision_end"]),
                         "L_decision": (prot("L")["decision_start"], prot("L")["decision_end"])}.items():
        n_days = len(pd.bdate_range(a, b)) * 252 / 261
        out[name] = {str(h): {"n_eff": int(n_days / h)} for h in rcfg()["horizons"]}
    return out


def _enriched_baselines(final, existing, h, task) -> dict:
    """Informativo (no elegible según el preregistro): baselines lineales con todas las variables de cada protocolo
    frente a la frecuencia/media histórica de su ventana de decisión."""
    from src.evaluation.stats_tests import diebold_mariano
    out = {}
    for name, protocol, hist in (("r5_logistic_long", "L", "r5_hist_mean_long"), ("r5_logistic_rich", "S", None)):
        pp = prot(protocol)
        hs = _r5_series(final, hist, h, task) if hist else _existing_series(existing, h, task, "hist_mean")
        for wname, (a, b) in (("decision", (pp["decision_start"], pp["decision_end"])), ("test", (rcfg()["test_start"], None))):
            df = _align({name: _r5_series(final, name, h, task), "hist": hs}, a, b)
            la, lb = _loss_vec(df[name], df["y"], task), _loss_vec(df["hist"], df["y"], task)
            out.setdefault(name, {})[wname] = {"pct_vs_hist": float(100 * (la.mean() / lb.mean() - 1)),
                                               "dm_p": diebold_mariano(la, lb, h)["p_value"], "n": int(len(df))}
    return out
