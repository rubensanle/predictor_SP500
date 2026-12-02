"""Ronda 6, auditoría de datos: cambios de base en las primeras publicaciones de ALFRED.

Problema detectado. `clean._macro_pit` calcula `yoy = v(m)/v(m-12) - 1` y `chg_short = v(m) - v(m-3)` con la
PRIMERA publicación de cada mes. Cuando la fuente cambia de año base (el IPC pasa de 1967=100 a 1982-84=100 en la
publicación de enero de 1988; la producción industrial cambia de base varias veces), la primera publicación del mes
nuevo está en otra escala que la de 12 meses antes. Por ejemplo, `cpi_yoy` vale −65 % de febrero de 1988 a febrero de
1989, y `real_fed_funds` +75 %.

Detección. Se calcula el cociente entre la primera publicación y la serie revisada actual de FRED. Un cambio de base
o de definición lo desplaza de forma persistente (mediana de los 6 meses siguientes frente a los 6 anteriores); una
revisión normal, no. Usar la serie revisada SOLO para
localizar el cambio no introduce información futura: el cambio de base se anuncia en la propia publicación.

Corrección (solo investigación). Las variables derivadas que mezclan bases se ponen a NaN en las sesiones afectadas:
- `yoy`: 12 meses (52 semanas) desde el cambio;
- `chg_short`: 3 meses (4 semanas).
Producción no se modifica.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.research.r6_common import log_experiment, write_r6
from src.utils.config import get_sources, path
from src.utils.io import read_parquet, write_parquet
from src.utils.logging_setup import get_logger

log = get_logger(__name__)
LATEST = path("data_processed") / "backtest" / "round6_fred_latest.parquet"
ALFRED = ["CPIAUCSL", "UNRATE", "PAYEMS", "INDPRO", "ICSA", "M2SL", "PERMIT", "UMCSENT"]
# Variable del dataset → (serie, componente derivado)
FEATURES = {"cpi_yoy": ("CPIAUCSL", "yoy"), "indpro_yoy": ("INDPRO", "yoy"), "unrate_chg_3m": ("UNRATE", "chg"),
            "payems_chg_3m": ("PAYEMS", "chg"), "claims_yoy": ("ICSA", "yoy"), "m2_yoy": ("M2SL", "yoy"),
            "permits_yoy": ("PERMIT", "yoy"), "umcsent_chg_3m": ("UMCSENT", "chg")}
# Umbral de cambio PERSISTENTE del cociente primera publicación / serie revisada (mediana de los 6 meses
# siguientes frente a los 6 anteriores). Una revisión normal no desplaza el cociente de forma duradera; un cambio de
# base o de definición sí. Series sin año base (paro, peticiones, permisos, confianza) no se examinan.
# Los umbrales separan los cambios de base y de definición (saltos del 5-57 %) de las revisiones anuales de nivel
# (1,5-3 % en la producción industrial), que también mezclan vintages pero no se corrigen aquí: requieren las
# vintages completas de ALFRED (output_type=1). Queda documentado como limitación.
THRESH = {"CPIAUCSL": 0.05, "INDPRO": 0.05, "PAYEMS": 0.015, "M2SL": 0.025, "PERMIT": None, "UMCSENT": None,
          "UNRATE": None, "ICSA": None}


def fetch_latest(series=ALFRED) -> pd.DataFrame:
    """Serie revisada actual de FRED (solo para localizar cambios de base). No imprime la clave."""
    from src.ingestion.fred import _limiter, api_key, build_params, parse_observations
    from src.ingestion.base import http_get
    from src.utils.config import get_config  # noqa: F401  (carga .env)
    key = api_key()
    if key is None:
        raise RuntimeError("Sin FRED_API_KEY")
    url = get_sources()["fred"]["api_url"]
    rows = []
    for sid in series:
        _limiter().wait()
        resp = http_get(url, params=build_params(sid, "latest", key))
        df = parse_observations(resp.json(), "latest")
        df = df[["value"]].assign(series=sid)
        rows.append(df)
    out = pd.concat(rows).reset_index()
    write_parquet(out, LATEST)
    return out


def detect_rebases(latest: pd.DataFrame | None = None) -> dict:
    latest = read_parquet(LATEST) if latest is None else latest
    events = {}
    for sid in ALFRED:
        thr = THRESH[sid]
        fr = read_parquet(path("data_interim") / "fred" / f"{sid}.parquet")["value"].astype(float).sort_index()
        lt = latest[latest["series"] == sid].set_index("date")["value"].astype(float).sort_index()
        lt.index = pd.to_datetime(lt.index)
        if thr is None:
            events[sid] = []
            continue
        ratio = np.log(fr) - np.log(lt.reindex(fr.index))
        ratio = ratio.dropna()
        after = ratio[::-1].rolling(6, min_periods=4).median()[::-1]          # meses k..k+5
        before = ratio.shift(1).rolling(6, min_periods=4).median()            # meses k-6..k-1
        shift = (after - before).dropna()
        # Un único evento por salto: el mes de mayor desplazamiento dentro de cada racha que supera el umbral.
        over = shift.abs() > thr
        ev = {}
        run = []
        for k in shift.index:
            if over[k]:
                run.append(k)
            elif run:
                best = max(run, key=lambda t: abs(shift[t]))
                ev[best] = shift[best]
                run = []
        if run:
            best = max(run, key=lambda t: abs(shift[t]))
            ev[best] = shift[best]
        d_fr, d_lt = np.log(fr).diff(), np.log(lt).diff()
        # Mes exacto del salto: el de mayor cambio del cociente cerca del evento (primer mes en la nueva base).
        jump = ratio.diff().abs()
        refined = {}
        for k, v in ev.items():
            pos = ratio.index.get_loc(k)
            win = jump.iloc[max(0, pos - 3): pos + 4]
            refined[win.idxmax()] = v
        ev = pd.Series(refined, dtype=float)
        events[sid] = [{"obs_month": str(k.date()), "first_release_change": float(d_fr.get(k, np.nan)),
                        "revised_change": float(d_lt.get(k, np.nan)), "persistent_shift": float(v)}
                       for k, v in ev.items()]
        log.info("%s: %d cambios de base o redefiniciones (umbral %.2f)", sid, len(ev), thr)
    return events


def affected_mask(dates: pd.DatetimeIndex, age_days: pd.Series, events: list[dict], kind: str, weekly=False) -> np.ndarray:
    """Sesiones cuya observación vigente está dentro de la ventana contaminada por un cambio de base."""
    obs = pd.DatetimeIndex(dates - pd.to_timedelta(age_days.values, unit="D"))
    mask = np.zeros(len(dates), bool)
    for e in events:
        k = pd.Timestamp(e["obs_month"])
        if weekly:
            span = pd.Timedelta(weeks=52 if kind == "yoy" else 4)
        else:
            span = pd.DateOffset(months=12 if kind == "yoy" else 3)
        mask |= np.asarray((obs >= k) & (obs < k + span))
    return mask


def corrected_features(data: pd.DataFrame, events: dict | None = None) -> tuple[pd.DataFrame, dict]:
    """Copia de `data` con las variables macro contaminadas a NaN (y `real_fed_funds` recalculado)."""
    if events is None:
        import json
        from src.research.r6_common import r6_path
        events = json.loads(r6_path("pit_rebase_events.json").read_text(encoding="utf-8"))["events"]
    mp = read_parquet(path("data_processed") / "macro_pit.parquet")
    mp.index = pd.to_datetime(mp.index)
    d = data.copy()
    report = {}
    for feat, (sid, kind) in FEATURES.items():
        if feat not in d or not events.get(sid):
            continue
        age = mp[f"{sid}_age_days"].reindex(d.index)
        ok = age.notna()
        m = np.zeros(len(d), bool)
        m[ok.values] = affected_mask(d.index[ok.values], age[ok], events[sid], kind, weekly=sid == "ICSA")
        report[feat] = {"sessions_set_nan": int(m.sum()), "non_nan_before": int(d[feat].notna().sum())}
        d.loc[m, feat] = np.nan
    if "real_fed_funds" in d and "cpi_yoy" in d:
        bad = d["cpi_yoy"].isna() & data["cpi_yoy"].notna()
        report["real_fed_funds"] = {"sessions_set_nan": int(bad.sum())}
        d.loc[bad, "real_fed_funds"] = np.nan
    return d, report


def stage_pit_audit(data: pd.DataFrame) -> dict:
    if not LATEST.exists():
        fetch_latest()
    events = detect_rebases()
    d2, rep = corrected_features(data, events)
    # Cuánto de cada ventana estaba contaminado
    from src.research.r6_common import WIN, window_mask
    share = {}
    for feat in rep:
        diff = data[feat].notna() & d2[feat].isna()
        share[feat] = {w: float(diff[window_mask(data.index, w)].mean()) for w in ("L_tune", "S_tune", "S_decision",
                                                                                  "L_decision", "test")}
        share[feat]["train_L_1955_1974"] = float(diff[(data.index >= "1955-01-01") & (data.index < "1975-01-01")].mean())
    out = {"events": events, "correction": rep, "share_of_sessions_affected": share,
           "note": "Corrección aplicada solo en investigación (src/research). Producción sin cambios."}
    out["impact"] = impact(data, d2)
    write_r6(out, "pit_rebase_events.json")
    log_experiment(
        id="R6-D01", fase="auditoria", linea="3", horizonte="todos", objetivo="integridad point-in-time",
        hipotesis="Las variables macro de primera publicación son coherentes en el tiempo",
        variables=", ".join(rep), modelo="-", ventana_evaluacion="1950-hoy",
        metrica="cambios de base detectados",
        valor=sum(len(v) for v in events.values()), decision="fallo de datos confirmado; corregido en investigación",
        motivo="yoy y cambios a 3 meses mezclan años base tras cada cambio de base de la primera publicación "
               "(IPC 1988, producción industrial 1953-2017); se ponen a NaN 12 (3) meses en las sesiones afectadas")
    return out


def impact(data: pd.DataFrame, fixed: pd.DataFrame) -> dict:
    """Impacto del fallo en resultados anteriores: modelos de producción que usan las variables afectadas
    (recalculados walk-forward con y sin corrección) y habilidad univariante de esas variables (auditoría C)."""
    from src.models.experiments import best_params, chosen_feature_set, feature_set
    from src.research.r6_common import WIN, dm_test, loss_vec, window_mask
    from src.research.r6_diag import univariate_skill
    from src.utils.config import get_config
    from src.validation.splits import yearly_folds
    from src.validation.walkforward import run_walk_forward
    affected = [f for f in FEATURES if f in data] + ["real_fed_funds"]
    folds = yearly_folds(data.index, get_config()["validation"]["oos_start"])
    out = {"production_models": {}, "univariate_L": {}}
    for task, model, h in (("clf", "logistic", 20), ("reg", "linear", 20), ("reg", "linear", 60),
                           ("clf", "logistic", 5), ("clf", "logistic", 60)):
        feats = feature_set(data, chosen_feature_set(task, model, h))
        used = [f for f in feats if f in affected]
        if not used:
            continue
        params = best_params(task, model, h)
        res = {}
        for tag, d in (("original", data), ("corregido", fixed)):
            res[tag] = run_walk_forward(d, feats, h, task, model, params, folds)
        rec = {"features_afectadas": used}
        for w in ("S_decision", "test"):
            a, b = res["corregido"], res["original"]
            m = window_mask(a.index, w) & a["y"].notna().values
            la, lb = loss_vec(a["pred"][m], a["y"][m], task), loss_vec(b["pred"].reindex(a.index)[m], a["y"][m], task)
            t = dm_test(la, lb, h)
            rec[w] = {"loss_original": float(lb.mean()), "loss_corregido": float(la.mean()), "pct": t["pct"],
                      "dm_p": t["p"], "max_abs_pred_diff": float((a["pred"] - b["pred"].reindex(a.index)).abs()[m].max())}
        out["production_models"][f"{task}|{model}|{h}"] = rec
        log.info("Impacto %s|%s|%s: %s", task, model, h, rec)
    for h in (5, 20, 60):
        feats = [f for f in ("cpi_yoy", "indpro_yoy", "real_fed_funds", "payems_chg_3m", "m2_yoy") if f in data]
        a = univariate_skill(data, feats, h, "L").set_index("feature")["skill_pct"]
        b = univariate_skill(fixed, feats, h, "L").set_index("feature")["skill_pct"]
        out["univariate_L"][str(h)] = {f: {"original": float(a[f]), "corregido": float(b[f])} for f in feats}
    return out
