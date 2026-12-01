"""Generación automática de docs/DATA_QUALITY_REPORT.md y docs/FEATURES_DOCUMENTATION.md.

Los informes se regeneran en cada ejecución de `scripts.build_dataset` a partir de los
diagnósticos reales (reports/data_quality.json y reports/feature_catalog.json).
"""
from __future__ import annotations

from src.features.catalog import FAMILY_DESCRIPTIONS
from src.utils.config import PROJECT_ROOT
from src.utils.io import read_jsonl
from src.utils.config import path

DOCS = PROJECT_ROOT / "docs"


def _fmt_dict(d: dict | None) -> str:
    if not d:
        return "-"
    return ", ".join(f"{k}={v}" for k, v in d.items() if v)


def write_quality_report(q: dict, catalog: dict) -> None:
    lines = [
        "# DATA_QUALITY_REPORT",
        "",
        "> Informe generado automáticamente por `python -m scripts.build_dataset` a partir de "
        "`reports/data_quality.json`. No editar a mano: se sobrescribe en cada ejecución.",
        "",
        f"- Generado (UTC): **{q['generated_at_utc']}**",
        f"- Última sesión cerrada según calendario NYSE: **{q['last_completed_session']}**",
        f"- Versión de datos (hash del panel procesado): **`{q['data_version']}`**",
        f"- Panel procesado: {q['panel']['rows']} sesiones × {q['panel']['columns']} columnas "
        f"({q['panel']['first_date']} → {q['panel']['last_date']})",
        "",
        "## 1. Resumen por serie",
        "",
        "| Serie | Proveedor | Filas último snapshot bruto | Duplicados en bruto | Filas consolidadas | "
        "Filas válidas | Eliminadas (motivo) | Rango |",
        "|---|---|---:|---:|---:|---:|---|---|",
    ]
    for sid, s in q["series"].items():
        if "valid_rows" not in s:
            lines.append(f"| {sid} | {s.get('provider')} | - | - | - | - | {s.get('status')} | - |")
            continue
        lines.append(
            f"| {sid} | {s['provider']} | {s['raw_rows_last_snapshot']} | {s['raw_duplicated_dates']} | "
            f"{s['interim_rows']} | {s['valid_rows']} | {_fmt_dict(s['removed'])} | "
            f"{s['first_date']} → {s['last_date']} |")
    lines += [
        "",
        "## 2. Diagnósticos de validación",
        "",
        "| Serie | % ausentes (consolidado) | Fechas inválidas | Huecos vs calendario NYSE | "
        "Fechas fuera de calendario | OHLC inconsistente | Movimientos extremos marcados | "
        "Rachas ≥5 valores idénticos | Saltos de unidades |",
        "|---|---|---|---:|---:|---|---:|---:|---|",
    ]
    for sid, s in q["series"].items():
        if "valid_rows" not in s:
            continue
        cal = s.get("calendar_check", {})
        miss = {k: v for k, v in s["missing_pct_interim"].items() if v}
        lines.append(
            f"| {sid} | {_fmt_dict(miss)} | {_fmt_dict(s['invalid_dates'])} | {cal.get('missing_sessions', 'n/a')} | "
            f"{cal.get('non_session_dates', 'n/a')} | {_fmt_dict(s.get('ohlc_inconsistencies'))} | "
            f"{s['extreme_moves_flagged']} | {s['stale_runs_5plus']} | {', '.join(s['unit_breaks_years']) or '-'} |")
    lines += ["", "### Ejemplos de movimientos extremos marcados (se CONSERVAN: son movimientos reales de mercado)", ""]
    for sid, s in q["series"].items():
        if s.get("extreme_moves_examples"):
            lines.append(f"- **{sid}**: {'; '.join(s['extreme_moves_examples'])}")
    lines += ["", "## 3. Transformaciones aplicadas", ""]
    any_t = False
    for sid, s in q["series"].items():
        for t in s.get("transformations", []):
            lines.append(f"- **{sid}**: {t}")
            any_t = True
    if not any_t:
        lines.append("- Ninguna.")
    lines += ["", "## 4. Alineación temporal al calendario del S&P 500", "",
              "Cada serie auxiliar se reindexa a las sesiones del ^GSPC con relleno hacia delante limitado "
              "(máx. 5 sesiones). Se contabilizan los valores rellenados y los huecos que permanecen.", "",
              "| Columna | Fechas fuera del calendario SPX (descartadas) | Valores rellenados (ffill) | "
              "Huecos tras el inicio de la serie |", "|---|---:|---:|---:|"]
    for col, a in q["alignment"].items():
        lines.append(f"| {col} | {a['dates_outside_spx_calendar']} | {a['ffilled']} | {a['missing_after_start']} |")
    cc = q.get("cross_checks", {}).get("SPY_adj_vs_GSPC")
    if cc:
        lines += ["", "## 5. Consistencia entre series", "",
                  f"- Retornos diarios de SPY (ajustado por dividendos) frente a ^GSPC: {cc['compared_days']} días "
                  f"comparados, correlación {cc['corr']}, {cc['days_above_tol']} días con diferencia > "
                  f"{cc['tolerance']:.0%} (ejemplos: {', '.join(cc['examples'])}). Las diferencias se concentran "
                  "en días de volatilidad extrema (desfase de cierre ETF/índice); no se corrige nada."]
    lines += ["", "### Comprobación de unidades de los rendimientos del Tesoro (se esperan % entre -1 y 20)", ""]
    for sid, u in q.get("yield_units_check", {}).items():
        lines.append(f"- {sid}: mín {u['min']}, máx {u['max']}, filas fuera de rango {u['out_of_range_rows']}")
    lines += ["", "## 6. Macro (FRED/ALFRED), EPU, FOMC, posicionamiento e índices internacionales", ""]
    for sid, m in q.get("macro", {}).items():
        lines.append(f"- {sid}: {_fmt_dict(m)}")
    if q.get("epu"):
        lines.append(f"- EPU: {_fmt_dict(q['epu'])}")
    if q.get("fomc"):
        lines.append(f"- FOMC: {_fmt_dict(q['fomc'])}")
    for sid, m in (q.get("positioning") or {}).items():
        lines.append(f"- {sid}: {_fmt_dict(m)}")
    if q.get("intl"):
        lines.append("- Índices internacionales (solo experimento de panel; calendario propio, sin alinear): " +
                     ", ".join(f"{k} {v.get('rows')} filas desde {v.get('first')}" for k, v in q["intl"].items()))
    changes = read_jsonl(path("data_raw") / "source_changes.jsonl")
    lines += ["", "## 7. Control de cambios en las fuentes", "",
              f"Eventos registrados en `data/raw/source_changes.jsonl`: **{len(changes)}**."]
    for c in changes[-15:]:
        lines.append(f"- {c.get('detected_at_utc')} {c.get('provider')}/{c.get('series_id')}: {c.get('type')} "
                     f"({c.get('rows', '')} filas {c.get('first', '')}..{c.get('last', '')})")
    lines += ["", "## 8. Tratamiento de cada tipo de problema", "",
              "| Problema | Detección | Tratamiento |", "|---|---|---|",
              "| Valores ausentes | % por columna | Se conservan como NaN; GBM los trata de forma nativa; modelos lineales "
              "imputan la mediana del periodo de entrenamiento (nunca de todo el dataset). |",
              "| Duplicados | fechas repetidas en el bruto y al consolidar | Se conserva la descarga más reciente. |",
              "| Fechas incorrectas | futuras, fines de semana, desordenadas | Se eliminan / ordenan. |",
              "| Sesión en curso | fecha > última sesión cerrada (calendario NYSE + 45 min) | Se elimina "
              "(periodo incompleto). |",
              "| Problemas de frecuencia / calendario | huecos y fechas extra frente a sesiones NYSE | Fechas extra "
              "se descartan al alinear; huecos ≤ 5 sesiones se rellenan hacia delante. |",
              "| Valores anómalos | |r| > 8 desviaciones robustas (MAD móvil) | Se MARCAN y se conservan. |",
              "| Precios ≤ 0 (p. ej. WTI 20-04-2020) | comprobación directa | NaN (no admiten logaritmo). |",
              "| OHLC inconsistente | high < max(open, close), low > min(open, close) | high/low a NaN. |",
              "| Cambios de unidades | saltos de escala anuales y rangos esperados | Se informa; no se detectó "
              "ninguno real (los marcados en tipos cercanos a cero se descartan por la heurística). |",
              "| Datos congelados | rachas ≥ 5 valores idénticos | Se informa (en tipos a corto plazo son reales). |",
              "| Zonas horarias | fechas de negociación de Nueva York sin hora | Índices normalizados sin zona. |",
              "| Revisiones de la fuente | comparación con la versión consolidada previa | Se registran en "
              "source_changes.jsonl; ALFRED se usa en modo primera publicación. |",
              ""]
    (DOCS / "DATA_QUALITY_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    write_features_doc(catalog)


def write_features_doc(catalog: dict) -> None:
    feats = catalog["features"]
    lines = [
        "# FEATURES_DOCUMENTATION",
        "",
        "> Generado automáticamente por `python -m scripts.build_dataset` (fuente: `reports/feature_catalog.json` "
        "y `src/features/engineering.py`).",
        "",
        f"- Versión del dataset: **`{catalog['dataset_version']}`** (datos `{catalog['data_version']}`)",
        f"- Número de variables: **{len(feats)}**",
        "",
        "## Principios",
        "",
        "1. Toda variable en la fecha t se calcula solo con información disponible al cierre de t "
        "(ventanas hacia atrás). Verificado por `tests/test_leakage.py` (truncado del futuro).",
        "2. Excepciones conocidas de antemano: calendario NYSE y fechas programadas del FOMC.",
        "3. Las variables macro usan la PRIMERA publicación (ALFRED) y solo desde la sesión siguiente a su "
        "publicación. EPU y series FRED diarias se retrasan 1 sesión.",
        "4. No se escala con todo el dataset: la estandarización (solo modelos lineales) se ajusta dentro de cada "
        "ventana de entrenamiento.",
        "5. Ausentes: NaN antes del inicio de cada serie. GBM: tratamiento nativo. Lineales: mediana del train.",
        "",
        "## Familias y justificación",
        "",
        "| Familia | Justificación |",
        "|---|---|",
    ]
    for fam, desc in FAMILY_DESCRIPTIONS.items():
        lines.append(f"| `{fam}` | {desc} |")
    lines += ["", "## Catálogo de variables", "",
              "| Nombre | Familia | Fuente | Frecuencia | Definición / transformación | Ventana | Disponibilidad | "
              "Primer dato | % ausente desde 1991 | Ausentes |", "|---|---|---|---|---|---|---|---|---:|---|"]
    for name, s in feats.items():
        lines.append(f"| `{name}` | {s['family']} | {s['source']} | {s['frequency']} | {s['definition']} | "
                     f"{s['window']} | {s['availability']} | {s['first_valid'] or 'sin datos'} | "
                     f"{s['missing_pct_since_1991']} | {s['missing']} |")
    lines += ["", "## Estadísticas de los objetivos", "",
              "| Horizonte | Observaciones | Retornos exactamente 0 | % subidas | Media | Desv. típica |",
              "|---:|---:|---:|---:|---:|---:|"]
    for h, t in catalog["targets"].items():
        lines.append(f"| {h} | {t['n']} | {t['n_zero']} | {t['pct_up']:.2%} | {t['mean']:.4%} | {t['std']:.4%} |")
    lines.append("")
    (DOCS / "FEATURES_DOCUMENTATION.md").write_text("\n".join(lines), encoding="utf-8")
