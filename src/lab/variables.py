"""Variables candidatas del laboratorio: especificación, carga point-in-time y comprobación de datos.

Fuentes:
- "panel": una columna del dataset diario (ya alineada point-in-time por el pipeline). Es la única fuente que se
  puede ADOPTAR en producción sin cambiar la ingesta, porque el flujo diario ya la calcula.
- "fred": una serie de FRED. Con `mode="alfred"` se usa la PRIMERA publicación de cada dato y su fecha real de
  publicación (sin mirar al futuro). Con `mode="fred"` (última versión) se exige un retardo de publicación y se
  advierte del riesgo de revisiones. Para adoptarla habría que añadirla antes a la ingesta diaria.
Toda observación es utilizable desde la sesión ESTRICTAMENTE posterior a su publicación (src.preprocessing.clean).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from src.utils.config import get_config, path

SOURCES = ("panel", "fred")
TRANSFORMS = ("level", "diff", "pct_change", "yoy", "zscore")
FREQUENCIES = ("daily", "weekly", "monthly", "quarterly")
_PER_YEAR = {"daily": 252, "weekly": 52, "monthly": 12, "quarterly": 4}


class VariableError(ValueError):
    pass


def validate_spec(spec: dict) -> dict:
    s = {k: v for k, v in (spec or {}).items() if v is not None}
    if s.get("source") not in SOURCES:
        raise VariableError(f"source debe ser una de: {', '.join(SOURCES)}")
    s.setdefault("transform", "level")
    if s["transform"] not in TRANSFORMS:
        raise VariableError(f"transform debe ser una de: {', '.join(TRANSFORMS)}")
    s.setdefault("frequency", "daily")
    if s["frequency"] not in FREQUENCIES:
        raise VariableError(f"frequency debe ser una de: {', '.join(FREQUENCIES)}")
    s["transform_periods"] = int(s.get("transform_periods") or (1 if s["transform"] in ("diff", "pct_change") else 0))
    if s["source"] == "panel":
        if not re.fullmatch(r"[A-Za-z0-9_]{1,80}", str(s.get("column", ""))):
            raise VariableError("column (nombre de columna del dataset) es obligatoria")
    else:
        sid = str(s.get("series_id", "")).upper()
        if not re.fullmatch(r"[A-Z0-9_]{1,40}", sid):
            raise VariableError("series_id de FRED no válido")
        s["series_id"] = sid
        s.setdefault("mode", "alfred" if s["frequency"] in ("monthly", "quarterly") else "fred")
        if s["mode"] not in ("alfred", "fred"):
            raise VariableError("mode debe ser alfred o fred")
        if s["mode"] == "fred":
            s["publication_lag_days"] = int(s.get("publication_lag_days", 1 if s["frequency"] == "daily" else -1))
            if s["publication_lag_days"] < 0:
                raise VariableError("Con mode=fred y frecuencia no diaria hay que indicar publication_lag_days "
                                    "(días entre la fecha del dato y su publicación) o usar mode=alfred")
    s.setdefault("name", s.get("column") or s.get("series_id"))
    return s


def sessions_index() -> pd.DatetimeIndex:
    p = path("data_processed") / "dataset.parquet"
    if not p.exists():
        raise VariableError("El laboratorio solo funciona en local: falta data/processed/dataset.parquet")
    return pd.DatetimeIndex(pd.read_parquet(p, columns=["close"]).index)


def _obs_transform(v: pd.Series, spec: dict) -> pd.Series:
    t, k = spec["transform"], spec["transform_periods"]
    if t == "diff":
        return v.diff(k or 1)
    if t == "pct_change":
        return v.pct_change(k or 1, fill_method=None)
    if t == "yoy":
        return v.pct_change(_PER_YEAR[spec["frequency"]], fill_method=None)
    return v


def load_variable(spec: dict) -> tuple[pd.Series, dict]:
    """Serie alineada a las sesiones (valor conocido al cierre de cada sesión) y notas sobre el método."""
    spec = validate_spec(spec)
    notes: list[str] = []
    if spec["source"] == "panel":
        p = path("data_processed") / "dataset.parquet"
        if not p.exists():
            raise VariableError("El laboratorio solo funciona en local: falta el dataset")
        try:
            s = pd.read_parquet(p, columns=[spec["column"]])[spec["column"]].astype(float)
        except Exception as exc:  # noqa: BLE001
            raise VariableError(f"La columna {spec['column']!r} no existe en el dataset") from exc
        notes.append("Columna del dataset diario: ya alineada point-in-time por el pipeline.")
        if spec["transform"] in ("diff", "pct_change", "yoy"):
            k = spec["transform_periods"] or (252 if spec["transform"] == "yoy" else 1)
            s = s.diff(k) if spec["transform"] == "diff" else s.pct_change(k, fill_method=None)
        method = "panel"
    else:
        from src.ingestion import fred
        from src.utils.config import get_config as _gc
        _gc()
        key = fred.api_key()
        if not key:
            raise VariableError("No hay clave de FRED configurada")
        try:
            df, _ = fred._fetch_chunk(spec["series_id"], spec["mode"], key, None, None)
        except Exception as exc:  # noqa: BLE001
            raise VariableError(f"No se pudo descargar {spec['series_id']}: {str(exc).replace(key, '***')[:200]}") \
                from None
        if df.empty:
            raise VariableError(f"{spec['series_id']} no tiene observaciones")
        v = _obs_transform(df["value"].astype(float), spec)
        if spec["mode"] == "alfred":
            available = pd.to_datetime(df["realtime_start"])
            notes.append("Primera publicación de cada dato (ALFRED) con su fecha real de publicación.")
            if spec["transform"] in ("yoy", "pct_change", "diff"):
                notes.append("Aviso: la transformación combina primeras publicaciones de meses distintos, que pueden "
                             "usar bases o metodologías diferentes (efecto documentado en la ronda 6).")
        else:
            lag = int(spec["publication_lag_days"])
            available = pd.Series(df.index + pd.Timedelta(days=lag), index=df.index)
            notes.append(f"Última versión publicada con un retardo supuesto de {lag} día(s). Si la serie se revisa, "
                         "hay riesgo de usar información que no se conocía en su momento.")
        from src.preprocessing.clean import pit_align
        idx = sessions_index()
        aligned = pit_align(pd.DataFrame({"v": v}), pd.Series(available.values, index=v.index), idx)
        s = aligned["v"].astype(float)
        method = spec["mode"]
    if spec["transform"] == "zscore":
        mu = s.rolling(252, min_periods=126).mean()
        sd = s.rolling(252, min_periods=126).std()
        s = (s - mu) / sd
        notes.append("Puntuación z con media y desviación de las 252 sesiones anteriores (solo pasado).")
    s = s.replace([np.inf, -np.inf], np.nan)
    s.name = spec["name"]
    return s, {"method": method, "notes": notes, "spec": spec}


def data_check(spec: dict) -> dict:
    """¿Hay datos suficientes y sin mirar al futuro para evaluar la variable? (no evalúa si predice)."""
    cfg = get_config()
    lab = cfg.get("lab", {})
    s, info = load_variable(spec)
    from src.evaluation.compare import windows
    vs, ve = windows()["validation"]
    val = s[(s.index >= pd.Timestamp(vs)) & (s.index <= pd.Timestamp(ve))]
    oos = s[s.index >= pd.Timestamp("2000-01-01")]
    cov_val = float(val.notna().mean()) if len(val) else 0.0
    valid = s.dropna()
    last_change = None
    if len(valid) > 1:
        changed = valid.ne(valid.shift())
        last_change = str(valid[changed].index[-1].date())
    stale = int((s.index > valid.index[-1]).sum()) if len(valid) else None
    ok = cov_val >= float(lab.get("min_validation_coverage", 0.8))
    warnings = list(info["notes"])
    if not ok:
        warnings.append(f"Cobertura en validación del {cov_val * 100:.0f} %: por debajo del mínimo exigido.")
    adoptable = info["spec"]["source"] == "panel"
    if not adoptable:
        warnings.append("Para adoptarla en producción habría que añadir antes la serie a la ingesta diaria.")
    return {"variable": info["spec"]["name"], "spec": info["spec"], "method": info["method"],
            "first_date": str(valid.index[0].date()) if len(valid) else None,
            "last_date": str(valid.index[-1].date()) if len(valid) else None,
            "last_value_change": last_change, "sessions_since_last_value": stale,
            "coverage_validation": round(cov_val, 4),
            "coverage_oos_2000": round(float(oos.notna().mean()), 4) if len(oos) else 0.0,
            "n_sessions_with_value": int(valid.size), "passes_data_check": ok, "adoptable_without_ingestion": adoptable,
            "warnings": warnings}
