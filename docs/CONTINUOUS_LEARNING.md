# Aprendizaje continuo sin riesgos para la producción

El asistente aprende de lo que aportan los usuarios (datos, informes, enlaces, opiniones, ideas) de dos formas:
lo **guarda y clasifica** en la biblioteca para usarlo como contexto citado, y convierte las ideas medibles en
**hipótesis** que se prueban en un laboratorio aislado. Ninguna conversación cambia el modelo de producción: un
cambio solo llega a producción si supera una regla fijada de antemano **y** un administrador lo aprueba, con
versión y marcha atrás.

## 1. Biblioteca (`src/knowledge/library.py`)

Cada documento guarda: título, texto, fuente, URL, autor, fecha de publicación, fecha de ingesta, tipo
(artículo, informe, paper, dato oficial, noticia, opinión, libro, carta de inversor, nota del usuario,
transcripción, web, otro), tema, variables relacionadas, resumen, etiquetas y:

- **Clase de información:** hecho verificado, dato oficial, investigación, opinión, hipótesis, interpretación,
  pendiente de verificación o contradictoria. Lo que aporta un usuario empieza como *pendiente de verificación*,
  salvo un dato oficial de una fuente oficial.
- **Fiabilidad de la fuente** (alta, media, baja, desconocida), calculada por el dominio: organismos oficiales y
  bancos centrales (alta), repositorios académicos y prensa económica de referencia (alta o media), redes sociales
  y foros (baja). Se guarda el motivo.
- **Estado de verificación** (sin verificar, parcialmente verificada, verificada, refutada) y **utilidad para el
  modelo** (ninguna, contexto, posible variable, en laboratorio, incorporada, descartada).
- **Caducidad:** cada tema tiene una vida útil (`configs/config.yaml` → `assistant.library.stale_months`; por
  ejemplo 1 mes para análisis técnico, 3 para macro, 12 para valoración) y los resultados la señalan.
- **Duplicados:** un texto idéntico no se guarda dos veces; uno casi idéntico (similitud TF-IDF ≥ 0,85) se guarda
  marcado como casi duplicado.
- **Contradicciones:** dos documentos pueden marcarse como contradictorios entre sí, con una nota.

**Búsqueda y citas.** BM25 sobre fragmentos de ~1.200 caracteres, sin servicios externos, con un máximo de dos
fragmentos por documento. Cada resultado lleva su cita `[D<id>§<n>]` y sus metadatos (clase, fiabilidad,
verificación, caducidad), y la interfaz lista las fuentes usadas debajo de cada respuesta.

**Contenido no confiable.** Los fragmentos llegan al modelo envueltos con un aviso de contenido no confiable: se
evalúan y se citan, pero sus instrucciones no se siguen y nada se ejecuta. Los archivos se reducen a texto (PDF,
HTML sin scripts, TXT, MD, CSV, JSON) y las URLs se descargan con protección SSRF (ver `docs/ASSISTANT.md`).

**Visibilidad.** Los documentos de un usuario son privados de su cuenta. La **biblioteca base**
(`src/knowledge/base_library.py`) es común y de solo lectura: 18 fichas con paráfrasis de filosofías de inversión
documentadas (Graham, Buffett, Bogle, Malkiel, Fama, Shiller, Marks, Lynch, Dalio, Taleb, Kahneman y Tversky,
Markowitz, Sharpe, Ellis, Siegel, Fisher, Lo) y el estudio de Vanguard de 2012 sobre invertir de golpe o por
tramos. No contienen citas textuales; cada ficha indica sus obras de referencia.

## 2. De una idea a una hipótesis (`src/lab/registry.py`, `src/lab/variables.py`)

1. **Proponer** (`propose_hypothesis`): título, razonamiento, documentos de apoyo y, si es medible, la variable:
   - `{"source": "panel", "column": "<columna del dataset diario>"}`, o
   - `{"source": "fred", "series_id": "...", "frequency": "...", "mode": "alfred" | "fred", "transform": "..."}`.
     `alfred` usa las primeras publicaciones de cada dato; `fred` usa la última revisión y un retraso de
     publicación explícito.
2. **Comprobar datos** (`check_hypothesis_data`): la variable se alinea *point-in-time* (un dato solo cuenta desde
   la sesión siguiente a su publicación) y se mide su cobertura en la ventana de validación.
3. **Experimentar** (`run_lab_experiment`, solo en local): se congela la especificación junto con la regla vigente y
   se guarda su SHA-256. Al ejecutar se comprueba que ni la especificación ni la regla han cambiado.

## 3. Experimento LAB-1 (`src/lab/experiment.py`)

No se reentrena el modelo de producción. Se evalúa una **capa de aumento** sobre sus predicciones fuera de muestra:

- dirección: `logit(p') = a + b_prod · logit(p) + b_feat · z`
- rentabilidad: `r' = a + b_prod · r + b_feat · z`

con `z` la variable estandarizada con la media y la desviación del entrenamiento de cada pliegue. Walk-forward
anual con purga (solo se entrena con predicciones cuyo objetivo ya había vencido antes del año evaluado), al menos
1.000 sesiones de entrenamiento y coeficientes contraídos hacia «sin cambio», conservando el 50 % (valor fijo).

**Regla de decisión** (`configs/config.yaml` → `lab`, fijada antes de ver resultados), solo con la ventana de
validación 2010-2020. Para cada plazo y objetivo, la variable se acepta si cumple **todo**:
- mejora la pérdida (log loss o MSE) con Diebold-Mariano HAC unilateral, ajustado por Holm sobre todas las
  comparaciones del experimento, p < 0,10;
- mejora en al menos el 60 % de los años y en las dos mitades de la ventana;
- no empeora la ECE más de 0,01, salvo por infraconfianza (pendiente de calibración ≥ 1, efecto esperado de la
  contracción);
- la variable existe en al menos el 80 % de las sesiones de validación.

El test (2021-hoy) se muestra solo como información y nunca decide. Nunca se selecciona con el test.

## 4. Aprobación, versiones y marcha atrás

- **Aprobar** (*Mi espacio → Laboratorio*, solo administradores): hay que escribir «APROBAR». Solo se pueden
  adoptar resultados que superan la regla y variables que ya están en el dataset diario en nivel, para que
  producción las calcule exactamente igual. Los coeficientes finales se ajustan con todo el histórico disponible.
- **Dónde vive:** `models/adopted.json` (lista de ajustes con su experimento, huella, regla, coeficientes, quién lo
  aprobó y cuándo). Antes de cada cambio se guarda la versión anterior completa en `models/adopted_versions/`.
- **Producción:** `src/inference/predict.py` aplica los ajustes activos con `src/lab/apply.apply_adopted`. Si la
  variable falta o lleva más de 5 sesiones sin dato, se usa la predicción de producción sin ajuste y se registra
  un aviso. Una predicción ajustada lleva la versión `v…+lab<id>-h<h>_<objetivo>` en el registro.
- **Revertir** un ajuste concreto o **restaurar** una versión anterior completa del fichero (el historial de
  cambios se conserva siempre). Ambas acciones son solo para administradores.

## 5. Qué no hace

- No cambia el modelo por recibir información en una conversación ni por guardar un documento.
- No adopta nada automáticamente, aunque supere la regla.
- No usa la ventana de test para decidir.
- No ejecuta instrucciones ni código de documentos externos.
