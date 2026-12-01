# LIMITATIONS

## 1. Capacidad predictiva

- **No se ha demostrado ventaja predictiva** sobre referencias simples en ningún horizonte (ver
  `MODEL_COMPARISON_REPORT.md`). Las probabilidades mostradas equivalen esencialmente a la frecuencia histórica
  de subidas (h ≥ 5) o a una logística casi constante (h = 1).
- Los hiperparámetros óptimos están en el extremo de máxima regularización de la rejilla (árboles de 1 nivel,
  50 iteraciones; C = 1e-4; alpha = 1e5). Ampliar la rejilla en esa dirección solo acercaría los modelos a una
  predicción constante, es decir, al baseline.
- Muestras efectivas pequeñas a 20 y 60 sesiones: en el test (~6 años) hay ~75 y ~25 periodos independientes.
  Las pruebas tienen poca potencia: una mejora real pequeña podría no detectarse.
- Cambios de régimen: los modelos entrenados en 1991-1999 fallaron en 2000-2009; los calibradores de
  2000-2009 empeoraron 2010-2020. Las relaciones históricas no son estables.

## 2. Datos

- Solo fuentes gratuitas: sin opciones detalladas, sin constituyentes con precios históricos (no hay breadth
  real sin sesgo de supervivencia), sin intradía, sin fundamentales point-in-time, sin noticias.
- **Macro no evaluada**: la API de FRED requiere una clave gratuita que no estaba disponible; el sitio web de
  FRED está bloqueado desde la red de desarrollo. El conector point-in-time (ALFRED) está implementado y
  probado con datos simulados en tests, pero **no se ha ejecutado contra la API real**.
- Las series FRED de spreads ICE BofA solo ofrecen 3 años desde abril de 2026.
- Yahoo Finance no tiene API oficial; puede cambiar o limitar el acceso sin aviso. Futuros continuos con
  saltos de roll. Hora de cierre del DXY posterior a la del índice (se usa en predicciones hechas tras las
  18:00 de Nueva York; ver `DATA_DICTIONARY.md`).
- EPU: valores congelados detectados en noviembre de 2026 (se anulan automáticamente).
- Cboe: VIX con 35 fechas fuera del calendario NYSE y OHLC inconsistente en 47 filas (solo se usa el cierre).

## 3. Metodología

- Los hiperparámetros se ajustaron con el conjunto `extended` y se reutilizan con `core` tras la ablación
  (dado que todos están en el extremo de regularización, el impacto esperado es mínimo).
- El conjunto de variables y el modelo se eligen ambos con la ventana de validación; por eso las métricas de
  validación son algo optimistas para los modelos con selección. El test final corrige este sesgo.
- La comparación "estrategia vs Buy & Hold" del informe es ilustrativa (h = 1, costes simplificados, sin
  tipo libre de riesgo) y no es una estrategia propuesta.
- ECE con predicciones casi constantes que derivan en el tiempo puede ser elevado por efecto temporal
  (caso h = 60).
- Reproducibilidad: XGBoost con submuestreo depende del número de hilos; se fija `model_n_jobs` en la
  configuración. Resultados idénticos requieren la misma configuración y versiones de librerías.

## 4. Operación y despliegue

- No se ha desplegado en ningún servicio público (requiere decisión y cuentas del usuario). Docker no está
  instalado en el equipo de desarrollo: `Dockerfile` y `docker-compose.yml` **no se han probado**.
- El workflow de GitHub Actions no se ha ejecutado (no hay repositorio remoto).
- Streamlit Community Cloud tiene almacenamiento efímero: el registro de predicciones se perdería sin la
  estrategia de persistencia descrita en `DEPLOYMENT.md`.
- La degradación en vivo solo puede medirse a partir de 30 predicciones evaluadas por horizonte (1,5 meses
  para h = 1; ~4 meses para h = 60 tras la primera evaluación).

## 5. Uso

- La app es informativa y experimental. Una probabilidad no es una certeza; un acierto direccional elevado
  en un mercado alcista no implica capacidad predictiva ni rentabilidad.
- No hay control de acceso en la app: si se publica, cualquiera con la URL podría verla (ver `DEPLOYMENT.md`).
