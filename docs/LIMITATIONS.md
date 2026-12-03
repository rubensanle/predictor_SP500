# LIMITATIONS

## 1. Capacidad predictiva

- **Dirección a 1 sesión: mejora real pero de origen informativo.** Supera a la frecuencia histórica en validación
  y test porque usa la sesión asiática posterior al cierre de Nueva York (*nowcast*). Solo es válida si la
  predicción se emite antes de la apertura de EE. UU. Esa información también está en los futuros del S&P 500,
  así que no es una oportunidad de inversión. Yahoo publica a veces el último cierre del Nikkei con retraso
  (valor vacío): entonces la media asiática usa solo los mercados disponibles y la salud avisa.
- **Dirección a 5-60 sesiones: no se ha demostrado ventaja predictiva** sobre referencias simples, ni
  siquiera con combinación de modelos, contracción, modelos parsimoniosos, historia desde 1953, panel de 9 índices,
  macro point-in-time, COT ni margen (ver `IMPROVEMENT_EXPERIMENTS.md`). Las probabilidades mostradas equivalen
  en la práctica a la frecuencia histórica de subidas o a logísticas muy regularizadas.
  **Excepción a 5 sesiones (ronda 7, en producción desde el 2-dic-2026):** la sesión asiática posterior al cierre, ortogonalizada
  frente al retorno de Nueva York del día, mejora la frecuencia histórica un 0,36 % de log loss en 2010-2020 y un 0,34 %
  en el test (`ROUND7_REPORT.md`). Es una mejora pequeña (la probabilidad se mueve 1,2 puntos de media) y de
  *nowcast*: solo vale antes de la apertura de EE. UU. Si falta el dato asiático, la predicción se aplaza; si se
  emite igualmente, equivale a la frecuencia histórica. La validación 2010-2020 ya se había consultado en rondas
  anteriores, así que la prueba definitiva serán las predicciones en vivo.
- **Riesgo**: la volatilidad, el rango y las caídas fuertes sí son predecibles a 1-20 sesiones, pero:
  - las caídas fuertes son raras, de modo que sus métricas descansan en pocos episodios (entre el 3 % y el 9 % de los días del test según el horizonte);
  - a 60 sesiones, la volatilidad usa desde el 3-dic-2026 un HAR de volatilidad realizada entrenado desde 1955
    (ronda 8, `ROUND8_REPORT.md`). Su ventaja está demostrada en 1990-2020, pero frente a la media histórica en
    2010-2020 y en el test, por separado, la mejora (−12,5 % y −13 % de error) no es significativa: confianza Moderada.
    El rango y la probabilidad de caída a 60 sesiones no superan a la referencia de forma demostrable;
  - una probabilidad de caída elevada no anticipa la dirección del mercado.
- Los hiperparámetros óptimos están en el extremo de máxima regularización de la rejilla (árboles de 1 nivel,
  50 iteraciones; C = 1e-4; alpha = 1e5). Ampliar la rejilla en esa dirección solo acercaría los modelos a una
  predicción constante, es decir, al baseline.
- Potencia estadística (ver `IMPROVEMENT_EXPERIMENTS.md`, ronda 4): con el test 2021-2026 la mejora mínima
  demostrable es ~0,5 % (h=5), ~2,9 % (h=20) y ~6,8 % (h=60) del log loss. Con una validación de 1990-2020 tampoco
  se encontró ninguna mejora a 5-60 sesiones.
- Muestras efectivas pequeñas a 20 y 60 sesiones: en el test (~6 años) hay ~75 y ~25 periodos independientes.
  Las pruebas tienen poca potencia: una mejora real pequeña podría no detectarse.
- Cambios de régimen: los modelos entrenados en 1991-1999 fallaron en 2000-2009; los calibradores de
  2000-2009 empeoraron 2010-2020. Las relaciones históricas no son estables.
- La ronda 5 lo confirma: los calibradores que contraen hacia 0,5 (temperatura) se eligieron en 2000-2009 y
  costaron 10-11 puntos de log loss en 2010-2020. La probabilidad publicada falla por régimen aunque esté bien
  calibrada en promedio: a 1 sesión, en el test, con volatilidad alta, dice 56 % y subió el 50 %. La app lo
  muestra en la tarjeta de evidencia histórica.
- La ronda 6 (`ROUND6_REPORT.md`) lo explica y lo amplía:
  - el efecto de cada régimen sobre la frecuencia de subidas **cambia de signo entre décadas**. A 60 sesiones, la
    diferencia entre volatilidad alta y baja fue +0,21, −0,18, +0,18 y −0,11 en 1975-1989, 2000-2009, 2010-2020 y
    el test;
  - el error dominante es el **nivel** de la tasa de subidas (54,9 % a 60 sesiones en 2000-2009 y 75,4 % en
    2010-2020). Ningún calibrador de los 12 probados lo corrige de forma estable;
  - el Platt sin restricción de signo invierte la mayoría de las series. Un AUC calibrado alto puede ser la
    inversión de un modelo anti-predictivo (caso de `r5_zoo` a 60 sesiones, AUC 0,698);
  - la logística de producción a 20 sesiones no discrimina (AUC 0,50 en 2010-2020 y 0,47 en el test). En la
    práctica es una frecuencia histórica.
- Las nulas por desplazamiento circular de la ronda 6 solo tienen 6 desplazamientos (p mínimo 1/7) y son poco
  potentes con objetivos persistentes: sirven para descartar grupos de variables, no para confirmarlos.
- La magnitud a 5 sesiones (P(subida > 1 %), escenarios) sí se predice, pero casi toda su información es
  volatilidad. No informa de la dirección.

## 2. Datos

- Valoraciones (Shiller): el fichero público va con retraso. Los beneficios llegan hasta mediados de 2024, por lo
  que el CAPE y sus derivados quedan sin dato desde marzo de 2026. No los usa ningún modelo de producción.
- Solo fuentes gratuitas: sin opciones detalladas, sin constituyentes con precios históricos (no hay breadth
  real sin sesgo de supervivencia), sin intradía, sin fundamentales point-in-time, sin noticias.
- Macro (FRED/ALFRED) evaluada con la API real desde el 1-dic-2026. Limitación: las series semanales solo
  tienen versiones guardadas desde 2009-2011 y las mensuales anteriores a los años 90 dependen de cómo ALFRED
  reconstruyó sus primeras publicaciones.
- **Cambios de base en las primeras publicaciones de ALFRED** (ronda 6). Cuando la agencia cambia el año base de un
  índice (CPI en 1988, INDPRO y PAYEMS varias veces, M2 en 1983 y 1996), las variaciones calculadas sobre primeras
  publicaciones comparan niveles de bases distintas: hay 20 casos (`reports/experiments/round6/pit_rebase_events.json`).
  El impacto medido en producción es ≤ 0,3 % de log loss y no cambia ninguna decisión. La investigación de la ronda 6
  usa la corrección (`src/research/r6_pit_fix.py`); producción no, porque necesita las *vintages* completas.
- COT: la regla de publicación (+3 días) supone un pequeño adelanto de información durante los cierres del
  Gobierno de EE. UU. (oct-2013, dic-2018/ene-2019), cuando la CFTC publicó con semanas de retraso.
- FINRA: no hay fechas de publicación históricas; se asume un retraso conservador de 50 días.
- La ventana de test se ha consultado en varias rondas (diagnóstico exploratorio y comparación de resultados),
  aunque nunca para decidir. La selección usa corrección de Holm por los 39 candidatos de cada horizonte.
- AAII: datos con licencia de la asociación; solo se usan internamente y no se publican en el repositorio.
- La ventana de test se consultó en un diagnóstico exploratorio antes de los bloques A y B. Las decisiones se
  tomaron solo con la validación, pero la confirmación definitiva serán las predicciones registradas en vivo.
- Cboe publica el VIX del día después de las 17:30 ET; si el flujo se ejecuta antes, se usa el valor anterior
  (con aviso).
- Las series FRED de spreads ICE BofA solo ofrecen 3 años desde abril de 2026.
- Yahoo Finance no tiene API oficial; puede cambiar o limitar el acceso sin aviso. Futuros continuos con
  saltos de roll. Hora de cierre del DXY posterior a la del índice (se usa en predicciones hechas tras las
  18:00 de Nueva York; ver `DATA_DICTIONARY.md`).
- EPU: valores congelados detectados en noviembre de 2026 (se anulan automáticamente).
- Cboe: VIX con 35 fechas fuera del calendario NYSE y OHLC inconsistente en 47 filas (solo se usa el cierre).

## 3. Metodología

- Los hiperparámetros de los modelos de dirección se ajustaron con el conjunto `extended` y se reutilizan con
  el conjunto elegido en la ablación. Como están en el extremo de regularización, el impacto esperado es mínimo.
- El conjunto de variables y el modelo se eligen ambos con la ventana de validación; por eso las métricas de
  validación son algo optimistas para los modelos con selección. El test final corrige este sesgo.
- La comparación "estrategia vs Buy & Hold" del informe es ilustrativa (h = 1, costes simplificados, sin
  tipo libre de riesgo) y no es una estrategia propuesta.
- ECE con predicciones casi constantes que derivan en el tiempo puede ser elevado por efecto temporal
  (caso h = 60).
- Reproducibilidad: XGBoost con submuestreo depende del número de hilos; se fija `model_n_jobs` en la
  configuración. Resultados idénticos requieren la misma configuración y versiones de librerías.

## 4. Operación y despliegue

- Si el equipo está suspendido a la hora programada (11:30 desde el 4-dic-2026; antes, 09:00), la tarea se ejecuta al despertarlo (2-dic-2026: a las 11:26). Si eso
  ocurre tras la apertura de Nueva York, la predicción a 1 sesión se registra como no válida (no sería ex ante) y
  el resto lleva un aviso. Desde el 2-dic-2026 la tarea despierta el equipo (WakeToRun) **solo si está enchufado**:
  el plan de energía permite los temporizadores de reactivación con corriente alterna y no con batería. Con
  batería, o si una utilidad del fabricante restablece su perfil de energía, vuelve a ejecutarse al despertar.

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
