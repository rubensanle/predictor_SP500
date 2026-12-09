"""Flujo operativo diario (pensado para ejecutarse tras el cierre, p. ej. 18:30 hora de Nueva York).

 1. Comprobar calendario bursátil (¿hay una sesión nueva cerrada?).
 2. Descargar datos (incremental).
 3. Validar datos y 4. actualizar datasets.
 5. Calcular features.
 6. Comprobar salud de datos; 7. generar y guardar predicciones (o marcarlas inválidas).
 8. Actualizar resultados de predicciones vencidas.
 9. Recalcular métricas en vivo y 10. registrar logs.

Uso:
    python -m scripts.run_daily            # ejecución normal
    python -m scripts.run_daily --force    # aunque no haya sesión nueva
    python -m scripts.run_daily --skip-ingestion
"""
from __future__ import annotations

import argparse
import sys
import traceback

from src.utils.config import path
from src.utils.io import append_jsonl, read_json, utc_now_str
from src.utils.logging_setup import get_logger
from src.utils.market_calendar import last_completed_session

log = get_logger("run_daily")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--skip-ingestion", action="store_true")
    args = ap.parse_args()
    run = {"started_at_utc": utc_now_str(), "steps": {}}
    try:
        expected = last_completed_session()
        last = read_json(path("data_processed") / "last_observation.json", {}).get("last_session_in_data")
        run["steps"]["calendar"] = {"last_completed_session": str(expected.date()), "last_in_data": last}
        log.info("1. Calendario: última sesión cerrada %s; último dato %s", expected.date(), last)
        if last == str(expected.date()) and not args.force:
            # Aunque el índice esté al día, una entrada clave puede haberse publicado tarde (p. ej. el VIX de
            # Cboe): en ese caso se vuelve a descargar.
            from src.monitoring.health import CRITICAL_INPUTS, IMPORTANT_INPUTS
            cols = read_json(path("data_processed") / "last_observation.json", {}).get("columns", {})
            stale = [c for c in CRITICAL_INPUTS + IMPORTANT_INPUTS if cols.get(c) and cols[c] < last]
            if stale:
                log.info("Índice al día pero entradas con retraso (%s): se repite la descarga", ", ".join(stale))
            else:
                log.info("Sin sesión nueva: solo se actualizan resultados vencidos y la salud del sistema")
                args.skip_ingestion = True

        if not args.skip_ingestion:
            from src.ingestion.pipeline import run_ingestion
            ing = run_ingestion("incremental")
            run["steps"]["ingestion"] = {"ok": ing["n_ok"], "error": ing["n_error"], "skipped": ing["n_skipped"]}

        from src.features.build import build_dataset
        from src.preprocessing.clean import build_processed
        from src.preprocessing.report import write_quality_report
        q = build_processed()
        cat = build_dataset()
        write_quality_report(q, cat)
        run["steps"]["dataset"] = {"data_version": q["data_version"], "last_date": q["panel"]["last_date"]}
        log.info("3-5. Datos validados y features calculadas (versión %s)", q["data_version"])

        from src.inference.predict import model_metadata, predict_and_register
        from src.inference.registry import PredictionRegistry
        from src.monitoring.health import run_health_checks
        meta = model_metadata()
        feats = sorted({f for hm in meta.get("horizons", {}).values() for f in hm["clf"].get("features", [])})
        health = run_health_checks(features=feats or None)
        run["steps"]["health"] = {"status": health["status"], "predictions_allowed": health["predictions_allowed"]}
        log.info("6. Salud: %s (predicciones permitidas: %s)", health["status"], health["predictions_allowed"])

        recs = predict_and_register(health)
        run["steps"]["predictions"] = [{"h": r["horizon"], "status": r["status"], "new": r.get("created")} for r in recs]

        from src.utils.io import read_parquet
        data = read_parquet(path("data_processed") / "dataset.parquet")
        from src.evaluation.reliability import write_current_regime
        run["steps"]["regime"] = write_current_regime(data)
        n_eval = PredictionRegistry().update_matured(data["close"])
        run["steps"]["matured_evaluated"] = n_eval
        log.info("8. Predicciones vencidas evaluadas: %d", n_eval)
        live = PredictionRegistry().live_metrics()
        run["steps"]["live_metrics"] = live
        run_health_checks(features=feats or None)  # 9. salud recalculada con las métricas en vivo
        # 10. Informes agregados del asistente (fiabilidad, parámetros del simulador). Nunca bloquea el flujo.
        try:
            from src.assistant.daily import refresh_assistant_reports
            run["steps"]["assistant_reports"] = refresh_assistant_reports()
        except Exception as exc:  # noqa: BLE001
            log.warning("Informes del asistente no actualizados: %s", exc)
            run["steps"]["assistant_reports"] = {"error": f"{type(exc).__name__}: {exc}"}
        run["status"] = "ok"
    except Exception as exc:  # noqa: BLE001
        log.exception("Fallo en el flujo diario")
        run["status"] = "error"
        run["error"] = f"{type(exc).__name__}: {exc}"
        run["traceback"] = traceback.format_exc()[-2000:]
    run["finished_at_utc"] = utc_now_str()
    append_jsonl(run, path("reports") / "monitoring" / "runs.jsonl")
    return 0 if run["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main())
