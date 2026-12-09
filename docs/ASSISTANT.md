# Asistente de análisis financiero, predicción y simulación

> **Estado (9/12/2026):** el asistente ya no forma parte de la aplicación. Se retiraron de la interfaz el chat, las cuentas, la biblioteca, el diario y el laboratorio porque usar la API de Claude tiene coste. El código (`src/assistant`, `src/knowledge`, `src/lab`) y sus tests se conservan; el simulador sigue en la app, en la página «Simulador Monte Carlo» (`app/simulator_ui.py`).


El asistente vive dentro de la aplicación de Streamlit (pestañas **Asistente**, **Simulador** y **Mi espacio**).
Actúa como un analista prudente: explica las predicciones del modelo con su fiabilidad, investiga con fuentes,
simula inversiones y ayuda a razonar decisiones. **No es asesoramiento financiero**, no ejecuta operaciones ni se
conecta con brokers, y no cambia el modelo de producción por lo que se diga en una conversación.

Principio de diseño: **el modelo de lenguaje solo razona y redacta; todas las cifras salen de herramientas**
(predicciones registradas, informes generados, simulaciones calculadas en Python, FRED, fuentes citadas).

## Arquitectura

| Pieza | Fichero | Qué hace |
|---|---|---|
| Interfaz | `app/assistant_ui.py` | Cuentas en la barra lateral, chat con streaming, simulador, «Mi espacio» |
| Bucle del asistente | `src/assistant/agent.py` | Prompt de sistema, límites de gasto, bucle en streaming con herramientas |
| Herramientas | `src/assistant/tools.py` | 19 herramientas propias + búsqueda y lectura web del servidor de Anthropic |
| Cuentas | `src/assistant/accounts.py` | Registro, acceso, bloqueo, administradores, exportar y borrar |
| Memoria | `src/assistant/memory.py` | Conversaciones, mensajes, recuerdos por cuenta, artefactos, consumo |
| Base de datos | `src/assistant/db.py` | SQLAlchemy Core: SQLite local o Postgres (`ASSISTANT_DATABASE_URL`) |
| Predicciones | `src/assistant/predictive.py` | Vista de las predicciones con su fiabilidad, historial, ficha del modelo |
| Fiabilidad | `src/evaluation/prediction_reliability.py` | Categorías de fiabilidad (informe `reports/assistant/reliability.json`) |
| Datos macro | `src/assistant/research.py` | Últimas observaciones de series oficiales de FRED |
| Diario | `src/assistant/journal.py` | Decisiones con foto congelada (SHA-256) y revisión al vencer |
| Simulación | `src/simulation/` | Modelo de mercado, motor Monte Carlo, estrés, renta fija |
| Biblioteca | `src/knowledge/` | Documentos clasificados, búsqueda con citas, ingesta segura de archivos y URLs |
| Laboratorio | `src/lab/` | Experimentos aislados, aprobación explícita, versiones y marcha atrás |

La operación diaria (`scripts/run_daily.py`, paso 10) regenera la fiabilidad y el modelo de mercado
(`src/assistant/daily.py`); `scripts/publish_artifacts.py` publica solo esos agregados (sin series diarias).

## Puesta en marcha

**Credenciales de la API de Claude** (nunca en el repositorio ni en la interfaz):
- en local, inicia sesión con `ant auth login` (cuenta de Claude Console, sin crear clave) o define la variable de
  entorno `ANTHROPIC_API_KEY`;
- en Streamlit Cloud, añade `ANTHROPIC_API_KEY` en *Settings → Secrets*; la app copia los secrets al entorno al
  arrancar (`assistant_ui.load_secrets_into_env`).

Sin credenciales, el chat muestra un aviso y el resto (simulador, biblioteca, diario, laboratorio) funciona.

**Base de datos.** Por defecto SQLite en `data/assistant/assistant.db` (ignorado por Git: contiene datos privados
de los usuarios y nunca se publica). En Streamlit Cloud el disco es efímero, así que para conservar cuentas y
memoria hay que definir `ASSISTANT_DATABASE_URL` con una base Postgres (por ejemplo
`postgresql+psycopg2://usuario:clave@host:5432/bd`). Las tablas se crean solas.

**Otras variables (opcionales):**
- `ASSISTANT_ADMIN_USERS=ana,luis`: cuentas con permiso para aprobar, revertir o restaurar cambios del laboratorio.
- `assistant.registration: invite` en `configs/config.yaml` + `ASSISTANT_INVITE_CODE`: registro solo con código.
- `FRED_API_KEY`: datos macro en la nube (en local ya está en `.env`).

**Control de gasto** (`configs/config.yaml` → `assistant`): modelo `claude-opus-5-5` con esfuerzo `medium`,
`daily_messages_per_account` (60; los administradores no tienen límite), `daily_output_tokens_global` (1,5 M),
`max_tool_rounds` (12), `web_search_max_uses` (5) y `web_fetch_max_uses` (3) por mensaje. El prompt de sistema
y las herramientas se cachean (`cache_control`), y cada ronda de herramientas reutiliza la caché de la anterior.

## Cuentas y memoria

- Contraseñas con scrypt y sal, mínimo 10 caracteres; tras 5 intentos fallidos la cuenta se bloquea 15 minutos.
  El mensaje de error no revela si el usuario existe.
- Todo se filtra por cuenta: conversaciones, recuerdos, biblioteca privada, diario, hipótesis y artefactos.
  Pedir un objeto de otra cuenta se trata como inexistente (tests en `tests/test_assistant_accounts.py`).
- **Memoria de la cuenta:** recuerdos de tipo perfil, preferencia, objetivo, hecho personal o nota. El asistente
  los guarda cuando el usuario expresa algo duradero (`remember_user_fact`), los recibe al empezar cada mensaje y
  los borra si se le pide. El usuario los ve y borra en *Mi espacio → Memoria*.
- **Historial:** se reenvían los últimos 24 mensajes de la conversación como texto visible; los bloques internos
  (herramientas, razonamiento) de turnos anteriores no se guardan.
- *Mi espacio → Cuenta* permite cambiar la contraseña, descargar todos los datos (JSON) y borrar la cuenta con
  todo su contenido.
- La sesión dura lo que la pestaña del navegador: al recargar hay que volver a entrar.

## Herramientas del asistente

| Herramienta | Uso |
|---|---|
| `get_current_predictions`, `get_prediction_history`, `get_model_info` | Predicciones vigentes con fiabilidad, historial con resultados reales, versión y criterios |
| `get_market_context`, `get_macro_data` | Técnico, volatilidad GARCH, régimen, dividendo, tipo a 3 meses, macro, crisis históricas; series de FRED |
| `run_investment_simulation`, `run_stress_test`, `evaluate_fixed_income` | Monte Carlo, escenarios de crisis, depósitos (TAE/TIN, bruto/neto) |
| `search_library`, `save_to_library` | Biblioteca con citas `[D<id>§<n>]`; guardar lo que aporta el usuario, clasificado |
| `remember_user_fact`, `forget_user_fact` | Memoria de la cuenta |
| `propose_hypothesis`, `check_hypothesis_data`, `run_lab_experiment`, `list_lab_items` | Laboratorio (sin tocar producción) |
| `record_decision`, `list_decisions`, `review_decision` | Diario de decisiones |
| `web_search`, `web_fetch` | Herramientas del servidor de Anthropic, con citas a las fuentes |

Cada entrada se valida con su esquema JSON antes de ejecutarse (con streaming de entradas el servidor no valida);
una entrada inválida vuelve al modelo como error (`INVALID_JSON`) sin ejecutar nada. Si la respuesta se corta por
longitud o el modelo rechaza la petición, las herramientas de ese turno no se ejecutan.

## Fiabilidad de las predicciones

La interfaz y el asistente distinguen tres cosas:
1. **Probabilidad**: lo que da el modelo para ese plazo (por ejemplo, 60 % de subida a 5 sesiones).
2. **Fiabilidad histórica**: cómo de bien ha discriminado y calibrado el modelo fuera de muestra.
3. **Incertidumbre**: rango del 80 %, volatilidad y probabilidad de caída fuerte.

Categorías (criterios fijados antes de calcularlas en `configs/config.yaml` → `reliability`, muestra 2010-hoy
fuera de muestra, AUC con intervalo bootstrap por bloques del 90 % y tamaño efectivo n/h):
- **Fiabilidad alta**: límite inferior del IC del AUC ≥ 0,60, ECE ≤ 0,03, AUC > 0,5 en ≥ 75 % de los años, n_eff ≥ 100.
- **Fiabilidad moderada**: límite inferior ≥ 0,52, AUC ≥ 0,55, ECE ≤ 0,05, ≥ 60 % de los años, n_eff ≥ 50.
- **Fiabilidad limitada**: el resto, con n_eff ≥ 30.
- **Evidencia insuficiente**: n_eff < 30.
- Con ≥ 30 predicciones evaluadas en vivo, un AUC en vivo ≤ 0,50 o una ECE > 0,10 rebajan un nivel.

Valores actuales (`reports/assistant/reliability.json`, generado 2026-12-08):

| Plazo | Categoría | AUC (IC 90 %) | ECE | Años con AUC > 0,5 | n efectivo |
|---|---|---|---|---|---|
| 1 sesión | Fiabilidad moderada | 0,579 (0,565–0,594) | 0,014 | 94 % | 4.253 |
| 5 sesiones | Fiabilidad limitada | 0,541 (0,525–0,559) | 0,031 | 94 % | 850 |
| 20 sesiones | Fiabilidad limitada | 0,488 (0,440–0,538) | 0,035 | 35 % | 212 |
| 60 sesiones | Fiabilidad limitada | 0,437 (0,327–0,536) | 0,097 | 0 % | 70 |

El acierto direccional no decide la categoría porque depende de la tendencia del mercado. Los motivos que se
muestran describen propiedades del propio modelo (discriminación, calibración, estabilidad, muestra, resultados en
vivo); no se comparan con modelos de referencia internos, pero los malos resultados se muestran tal cual.

## Simulación de inversiones

Se calcula en Python (`src/simulation/engine.py`), separada del modelo de lenguaje, con números aleatorios comunes:
todas las estrategias se comparan sobre las mismas trayectorias.

- **Modelos de escenarios:** GJR-GARCH(1,1) con innovaciones t ajustado desde 1950 y simulación con residuos
  históricos filtrados, que parte de la volatilidad actual (por defecto; deriva igual a la media histórica y
  varianza acotada por el máximo ajustado); bootstrap estacionario por bloques (solo en local, necesita la serie
  diaria); t de Student independiente; dos regímenes de Markov (calma y turbulencia, desde 1990).
- **Estrategias:** invertir todo hoy, esperar N meses, por tramos (DCA), liquidez, cartera mixta con o sin
  rebalanceo anual y renta fija.
- **Resultados:** percentiles 5/10/25/50/75/90/95 del valor final neto, probabilidad de ganar y de perder (y de
  perder más del 10 % o 20 %), VaR y CVaR al 95 %, caída máxima durante el camino, rentabilidad anualizada, cifras
  reales con inflación y probabilidad de que una estrategia supere a otra.
- **Costes y contexto:** dividendo reinvertido (estimación actual con SPY), comisión anual, coste de compra,
  remuneración de la liquidez, inflación, impuesto único sobre la ganancia (simplificación), aportaciones
  mensuales e inversor en euros con riesgo de cambio EUR/USD (volatilidad y correlación estimadas con DEXUSEU).
- **Estrés:** trayectorias deterministas que reproducen la profundidad y duración de las crisis históricas de más
  del 30 % (invirtiendo en el máximo previo) o una caída definida por el usuario.
- **Renta fija:** conversión entre TAE, TIN (con o sin capitalización) y tipo del periodo, bruto o neto, con
  comisiones e inflación. Si la base del tipo no está clara, se muestran las tres lecturas y se pregunta.
- **Límites:** hasta 30 años, 50.000 trayectorias y 6 estrategias. 10.000 trayectorias a 5 años tardan ~2 s.

Cada resultado incluye sus supuestos. Una simulación describe escenarios posibles; no es una predicción.

## Diario de decisiones

`record_decision` (o *Mi espacio → Diario*) guarda importe, divisa, plazo, decisión, motivo, riesgos y fuentes con
una **foto congelada** del contexto: predicciones con su fiabilidad, ficha del modelo, régimen y la simulación si la
hubo, más su huella SHA-256 (al leerla se comprueba que no se ha alterado). Al vencer el plazo se puede revisar:
rentabilidad real del índice frente a lo esperado, si cayó dentro del rango del 80 % y en qué percentil de la
simulación quedó. La revisión recuerda que una decisión se juzga por la información y el razonamiento que había,
no solo por el resultado.

## Seguridad

- Claves solo en variables de entorno o secrets (`.env` y `.streamlit/secrets.toml` están en `.gitignore`).
- Documentos, páginas web, resultados de búsqueda y fragmentos de la biblioteca son **contenido no confiable**: se
  entregan al modelo marcados como tales, el prompt le ordena ignorar cualquier instrucción que contengan y avisar,
  y ninguna herramienta ejecuta código.
- Ingesta de URLs con protección SSRF: solo http/https, puertos 80/443, sin credenciales en la URL, resolución DNS
  que rechaza direcciones privadas, locales, reservadas o CGNAT, redirecciones comprobadas una a una, 8 MB y 15 s.
- Las herramientas no pueden modificar la producción: adoptar, revertir o restaurar cambios del laboratorio solo se
  hace desde la interfaz, por un administrador y escribiendo «APROBAR».
- Los datos de los usuarios están en la base de datos del asistente, que nunca se publica.

## Tests

`tests/test_assistant_accounts.py`, `test_assistant_agent.py` (bucle con un cliente falso, sin red ni coste),
`test_assistant_journal.py`, `test_simulation.py`, `test_knowledge.py`, `test_lab.py` y
`test_integration_app_api.py` (la app completa con AppTest: pestañas, registro y memoria).

## Limitaciones

- El chat necesita credenciales de la API de Claude y cada mensaje tiene coste (más con búsquedas web).
- El bootstrap histórico y el laboratorio necesitan los datos completos: solo funcionan en la instalación local.
- Sin `ASSISTANT_DATABASE_URL`, en la nube las cuentas se pierden al reiniciar la app.
- Las simulaciones dependen de sus supuestos (deriva histórica, volatilidad, impuesto único simplificado) y no
  incluyen todos los riesgos (por ejemplo, cambios de régimen sin precedentes o costes fiscales reales).
