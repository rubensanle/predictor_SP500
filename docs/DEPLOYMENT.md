# DEPLOYMENT

> Estado: el proyecto está **preparado** para desplegarse pero **no se ha desplegado** en ningún servicio
> público: requiere decidir dónde, crear cuentas y, si los datos no deben ser públicos, control de acceso.
> Verificado: ejecución local completa (pipeline + app + API) en Windows 11 / Python 3.12.
> No verificado: Docker (no instalado en el equipo de desarrollo) y GitHub Actions (sin repositorio remoto).

## 1. Ejecución local (verificada)

```powershell
cd C:\Users\34620\Desktop\predictorSP500
.\.venv\Scripts\python.exe -m pip install -r requirements.txt     # si se parte de un entorno nuevo
.\.venv\Scripts\python.exe -m scripts.bootstrap                     # primera vez: datos + experimentos + modelo
.\.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py    # http://localhost:8501
.\.venv\Scripts\python.exe -m uvicorn src.api.main:app --port 8000  # API opcional: http://localhost:8000/docs
```

Actualización diaria: `python -m scripts.run_daily` **por la mañana (hora de Madrid), antes de la apertura de
Nueva York**, cuando ya están publicados todos los datos de la sesión anterior. El VIX de Cboe no estaba
disponible a las 17:30 ET del 1-dic-2026. Si se ejecuta antes, el sistema avisa y repite la descarga en la
siguiente ejecución. Programación en Windows: `scripts/register_windows_task.ps1` (crea una tarea de martes a
sábado a las 08:30; revisar antes de ejecutar). En Linux: `30 7 * * 2-6 cd /ruta && .venv/bin/python -m scripts.run_daily`.

## 2. Variables de entorno y secretos

| Variable | Uso | Obligatoria |
|---|---|---|
| `FRED_API_KEY` | Macro point-in-time (FRED/ALFRED) | No (sin ella se omite la familia macro) |
| `SP500_DATA_ROOT` | Carpeta de datos alternativa (volumen persistente) | No |
| `RUN_NETWORK_TESTS` | Activa tests con descarga real | No |

Local: fichero `.env` (copiar `.env.example`; está en `.gitignore`). Streamlit Cloud: *Secrets* del panel.
GitHub Actions: *Repository secrets*. Nunca se escriben claves en código, snapshots ni logs.

## 3. Opción A — Docker Compose con persistencia (recomendada si se quiere un servidor)

```bash
cp .env.example .env            # y rellenar
docker compose up -d --build    # app :8501, api :8000, pipeline (bucle horario)
docker compose run --rm pipeline python -m scripts.bootstrap   # primera carga
```
- Volumen `sp500_data` para `data/` (bruto, procesado, registro SQLite); `models/` y `reports/` montados.
- Exponer a Internet solo detrás de un proxy inverso con HTTPS y autenticación (p. ej. Caddy/Nginx con
  basic auth u OAuth2 Proxy), porque la app no tiene control de acceso propio.
- Copias de seguridad: `data/predictions/predictions.db`, `models/`, `reports/` (p. ej. diario).

## 4. Opción B — Streamlit Community Cloud (MVP gratuito, con limitaciones)

Limitaciones: almacenamiento efímero (se pierde al reiniciar), recursos limitados, la app se duerme sin
uso, y las apps son públicas salvo que se restrinja el acceso por correo (disponible en la plataforma).

Estrategia de persistencia propuesta:
1. Repositorio **privado** en GitHub (los datos de Yahoo/Cboe no pueden redistribuirse).
2. `.github/workflows/daily.yml` ejecuta el pipeline en GitHub Actions L-V 22:30 UTC y versiona solo
   artefactos derivados: `predictions.db`, `metrics_summary.json`, `health.json`, catálogo, metadatos del
   modelo y `app_snapshot.parquet` (400 sesiones con cierre/VIX/volatilidad para el gráfico). Los datos brutos
   se conservan en la caché de Actions, no en Git.
3. En Streamlit Cloud: *New app* → repositorio → `app/streamlit_app.py`, Python 3.12. La app es de solo
   lectura y funciona sin el dataset completo (muestra avisos si falta el backtest).
4. Restringir visibilidad de la app a los correos autorizados.

## 5. Opción C — VM pequeña (mayor persistencia y control)
Cualquier VM Linux con Docker: Opción A + `systemd`/cron + backups. Recomendable si se quiere alta
disponibilidad o la versión B con usuarios.

## 6. Logs y errores
- `logs/pipeline.log` (rotativo); `reports/monitoring/runs.jsonl` (estado de cada flujo con traza).
- La app no se cae si faltan artefactos: muestra avisos ("no hay predicciones", "datos no fiables").
- `GET /health` de la API devuelve el estado de la monitorización.

## 7. Actualizar modelos
```powershell
.\.venv\Scripts\python.exe -m scripts.run_experiments --stage all
.\.venv\Scripts\python.exe -m scripts.train_production
```
La nueva versión se registra en `models/registry.json` y se activa en `models/production.json`. Las
predicciones antiguas conservan la versión con la que se emitieron.
