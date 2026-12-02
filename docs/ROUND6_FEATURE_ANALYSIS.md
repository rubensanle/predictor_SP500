# Ronda 6 — Análisis de variables, objetivos y datos *point-in-time*

Documento escrito a mano. Las cifras salen de:
- `reports/experiments/round6/diag_near_constant.json` (variables individuales);
- `lines_tune.json` (grupos);
- `tune_results.json` y `decision.json` (objetivos alternativos);
- `alt_targets_vol_only.json` (descomposición);
- `pit_rebase_events.json` (auditoría *point-in-time*).

Código: `src/research/r6_diag.py`, `r6_lines.py`, `r6_models.py` y `r6_pit_fix.py`. Figuras:
`docs/figures/round6/groups_increment.png`, `alt_targets_skill.png` y `diag_near_constant.png`.

## 1. Resumen

1. **Ninguna variable ni grupo de variables aporta información estable sobre la dirección** a 5, 20 o 60 sesiones.
   La mejor variable individual no se distingue del máximo que produce el azar (auditoría C). Añadir un
   grupo al núcleo empeora la predicción de la subida en 33 de los 36 casos del protocolo S.
2. **La magnitud sí es predecible, y casi toda su información es volatilidad.**
   - Un movimiento extremo (|r| > e) se predice con un 15-18 % de habilidad en el protocolo S.
   - La log-volatilidad futura, con un 51-63 %.
   - La volatilidad implícita añade unos 6 puntos a la log-volatilidad a 5 y 20 sesiones sobre la realizada.
3. **Los objetivos alternativos que superan la regla de §7 son de magnitud, no de dirección.** Son 6 salidas:
   - a 5 sesiones, P(subida > 1 %) en S y en L;
   - a 5 sesiones, P(caída > 1 %) en S;
   - a 5 sesiones, los tres escenarios en S y en L;
   - a 20 sesiones, los tres escenarios en L.

   Un modelo con una sola variable de volatilidad conserva entre el 71 % y el 115 % de su habilidad en la ventana
   de decisión, y entre el 36 % y el 75 % en el test.
4. **Se ha encontrado un error de datos.** Las primeras publicaciones de ALFRED mezclan años base: 20 cambios de base
   en CPI, INDPRO, PAYEMS y M2. Su impacto en producción es pequeño (≤ 0,3 % de log loss) y no cambia ninguna
   conclusión anterior.

## 2. Variables individuales (auditoría C)

Detalle en `ROUND6_RESEARCH_PLAN.md` §1.3. Para cada variable, logística *walk-forward* univariante en la ventana de
ajuste, frente a 12 desplazamientos circulares del objetivo en bloques de 378 sesiones:

| Protocolo y horizonte | Variables | Mejor habilidad | Máximo medio bajo la nula | P(máx. nulo ≥ observado) |
|---|---|---|---|---|
| S, 5 | 133 | 0,70 % | 0,57 % | 0,42 |
| S, 20 | 133 | 1,79 % | 1,77 % | 0,42 |
| S, 60 | 133 | 5,36 % | 6,28 % | 0,75 |
| L, 5 | 75 | 0,30 % | 0,34 % | 0,58 |
| L, 20 | 75 | 0,86 % | 0,86 % | 0,42 |
| L, 60 | 75 | 2,98 % | 2,31 % | 0,25 |

La variable de mayor habilidad (`div_yield` en S a 20 y 60, `indpro_yoy` en L a 60) tiene la habilidad que cabe
esperar del máximo de 75-133 variables sin información.

## 3. Aportación incremental por grupo (línea 3)

**Diseño.**
- Núcleo fijo: `log_rv_20`, `dist_sma200` y `mom_12_1`. Se compara núcleo + grupo frente al núcleo solo.
- Modelos: logística L2 (C = 0,01) para subida y movimiento extremo, Ridge para la log-volatilidad.
- *Walk-forward* en la ventana de ajuste de cada protocolo:
  - S: entrenamiento desde 1991, evaluación 2000-2009;
  - L: entrenamiento desde 1955, evaluación 1975-1989.
- Solo entran las variables con cobertura ≥ 90 % en la ventana; si no queda ninguna, la celda es "–".
- Nula: 6 desplazamientos circulares del objetivo.

**Límites del contraste.**
- Con 6 desplazamientos, el p de permutación más pequeño posible es 1/7 = 0,14. La nula sirve para cribar, no
  para declarar significación.
- En objetivos muy persistentes (log-volatilidad), desplazar el objetivo no destruye la relación espuria con
  variables también persistentes. La nula sale muy dispersa: con la volatilidad implícita en S a 20 sesiones, Δ
  nulos de media +6,65 y máximo +19,2 puntos. Allí la nula es poco informativa y conviene leer el Δ observado con
  cautela.
- En la tabla, ● marca Δ > 0 que supera los 6 desplazamientos nulos.

**Objetivo: subida**

| Grupo | S 5 | S 20 | S 60 | L 5 | L 20 | L 60 |
|---|---|---|---|---|---|---|
| *Núcleo (habilidad, %)* | −1,00 | −2,38 | −2,82 | −0,36 | −0,27 | +0,35 |
| vol_implicita | −0,59 | −2,35 | −2,26 | – | – | – |
| vol_realizada | −1,83 | −6,72 | −16,55 | +0,00 ● | −0,56 | +2,29 ● |
| tipos_curva | −5,82 | −16,46 | −24,99 | −1,11 | −4,83 | −9,59 |
| credito | −2,33 | −3,65 | −13,46 | +0,19 | −0,53 | −1,52 |
| divisas_materias | −0,05 | −0,50 | −0,83 | – | – | – |
| macro | −3,57 | −12,85 | −9,79 | −0,38 | −0,55 | −2,37 |
| posicion_sentimiento | −1,13 | −4,69 | −2,02 | – | – | – |
| amplitud_indices | −0,53 | −3,70 | −4,01 | – | – | – |
| valoracion | −3,12 | −13,25 | −19,50 | −0,45 | −1,75 | −0,23 |
| calendario | +0,24 | −0,03 | −2,43 | −0,13 | +0,14 | +0,46 ● |
| tecnico | −0,48 | −2,68 | −4,12 | −0,60 | −1,24 | −1,74 |
| correlaciones | +0,15 | −0,37 | +2,22 ● | – | – | – |

**Objetivo: movimiento extremo |r| > e**

| Grupo | S 5 | S 20 | S 60 | L 5 | L 20 | L 60 |
|---|---|---|---|---|---|---|
| *Núcleo (habilidad, %)* | +18,51 | +15,29 | +14,72 | +1,28 | +1,10 | +0,20 |
| vol_implicita | +0,56 | +0,97 ● | −6,69 | – | – | – |
| vol_realizada | −1,49 | −3,66 | −10,21 | −1,07 | −4,35 | −15,22 |
| tipos_curva | −2,31 | −8,35 | −19,87 | −1,13 | −0,38 | +1,01 ● |
| credito | −2,99 | −5,86 | −16,26 | −0,99 | +0,57 | +3,70 ● |
| divisas_materias | −0,04 | −0,32 | +0,41 | – | – | – |
| macro | −2,47 | −0,99 | −8,15 | −0,54 | −0,11 | +2,50 ● |
| posicion_sentimiento | −3,90 | −4,29 | −6,55 | – | – | – |
| amplitud_indices | −1,84 | −5,97 | −11,41 | – | – | – |
| valoracion | −1,20 | −2,21 | −15,46 | −0,19 | −1,71 | −5,60 |
| calendario | −0,30 | −0,81 | −1,83 | −0,08 | +0,32 ● | −0,76 |
| tecnico | +0,91 | −1,61 | −2,26 | +0,83 | −0,20 | −2,84 |
| correlaciones | −0,27 | +0,09 | −0,46 | – | – | – |

**Objetivo: log-volatilidad futura**

| Grupo | S 5 | S 20 | S 60 | L 5 | L 20 | L 60 |
|---|---|---|---|---|---|---|
| *Núcleo (habilidad, %)* | +60,28 | +63,36 | +50,92 | +29,59 | +41,30 | +33,70 |
| vol_implicita | +6,51 | +6,19 | +2,01 | – | – | – |
| vol_realizada | −0,29 | +0,30 | −3,87 | −1,52 | +0,01 | −2,42 |
| tipos_curva | −4,55 | −5,67 | −5,29 | +3,29 | +4,19 ● | +1,25 ● |
| credito | −0,07 | −0,90 | −6,63 | +4,03 | +3,98 | +1,13 |
| divisas_materias | −0,44 | −0,62 | −0,54 | – | – | – |
| macro | −1,85 | +0,11 ● | +6,44 ● | −0,46 | −0,88 | −1,31 |
| posicion_sentimiento | −5,65 | −15,14 | −18,43 | – | – | – |
| amplitud_indices | −4,78 | −7,71 | −15,14 | – | – | – |
| valoracion | −2,66 | −6,75 | −18,11 | −3,27 | −9,79 | −19,06 |
| calendario | −0,37 | −0,52 | −0,21 | +0,07 | +0,90 ● | +1,80 ● |
| tecnico | +4,63 | +4,85 | +3,09 | −0,37 | −2,38 | −1,99 |
| correlaciones | +1,63 | +1,89 | +2,86 | – | – | – |

**Lectura.**
- **Dirección.** En el protocolo S, ningún grupo mejora al núcleo salvo calendario a 5 sesiones (+0,24, sin
  superar la nula) y correlaciones a 60 (+2,22 ●). Este último es una sola variable con unas 40 observaciones
  independientes y un p mínimo de 0,14. Los demás grupos restan hasta 25 puntos: es el coste de estimar más
  coeficientes con pocas observaciones independientes. En L, volatilidad realizada (+2,29 ●) y calendario
  (+0,46 ●) a 60 sesiones son las únicas aportaciones positivas que superan la nula. El núcleo L a 60 tiene una
  habilidad de +0,35 %.
- **Movimiento extremo.** El núcleo ya contiene casi toda la información (habilidad del 15-18 % en S). Solo la
  volatilidad implícita (+0,56 a 5 y +0,97 ● a 20) y el análisis técnico a 5 (+0,91) suman algo. En L, crédito,
  macro y curva suman entre 1 y 3,7 puntos a 60 sesiones, superando la nula, sobre un núcleo de habilidad casi
  nula (+0,20 %).
- **Log-volatilidad.**
  - La volatilidad implícita suma +6,5 y +6,2 puntos a 5 y 20 sesiones. Es la aportación más grande de la tabla y
    coincide con la literatura (el VIX contiene información prospectiva), aunque la nula sea poco informativa.
  - El análisis técnico suma +4,6 y +4,9.
  - Macro suma +6,4 ● a 60 sesiones.
  - En L, curva y crédito suman 3-4 puntos a 5 y 20.
- **Grupos sin aportación en ningún objetivo:** divisas y materias primas, posicionamiento y sentimiento
  (resta hasta 18 puntos), amplitud e índices, y valoración.

### Sobre los otros mercados (petición de la línea 3)

| Mercado o fuente | Disponible desde | Grupo | Aporta a la dirección | Aporta a la magnitud |
|---|---|---|---|---|
| Nasdaq 100, Russell 2000 | 1990 | amplitud e índices | No | No |
| NYSE Composite / Transportes | 1966 / 1992 | amplitud e índices | No | No |
| Índices internacionales | varios | panel de las rondas 2-4 | No (`panel_*`) | — |
| Equiponderado (RSP), sectores, emergentes | 2003 / 1999 / 2003 | amplitud e índices | No | No |
| Letras y bonos del Tesoro, fondos federales | 1960-1977 / 1954 | tipos y curva | No | Sí en L (3-4 puntos) |
| Crédito (Baa − Aaa, Baa − 10 años, HYG, LQD) | 1953 / 1986 / 2007 / 2002 | crédito | No | Sí en L a 60 |
| VIX, SKEW | 1990 | volatilidad implícita | No | **Sí** (+6 puntos en log-vol) |
| Dólar / oro, petróleo, cobre | 1971 / 2000 | divisas y materias | No | No |
| Macro ALFRED (IP, nóminas, paro, CPI, M2, permisos, Michigan, peticiones) | 1953-2010 según la serie | macro | No | Sí a 60 en S |

Fechas: primera sesión con la variable derivada válida en `dataset.parquet`.

No hay en este proyecto, gratis y *point-in-time*:
- Advance/Decline;
- porcentaje de componentes sobre medias;
- concentración por compañías (requiere constituyentes sin sesgo de supervivencia);
- put/call histórico;
- PMI/ISM con fechas de publicación;
- estructura temporal completa del VIX antes de 2006.

Se usan aproximaciones:
- RSP/SPY para la concentración;
- sectores sobre su media para la participación;
- VIX9D, VIX3M y VVIX para la estructura, solo desde 2006-2011.

## 4. Objetivos alternativos (línea 1)

**Diseño.** Por horizonte y protocolo, la logística (o la multinomial y el Ridge) con `STRUCT_S` o `STRUCT_L` se
compara con la frecuencia incondicional de su pliegue. C ∈ {0,001; 0,01; 0,1} se elige en el ajuste. Los umbrales
se fijaron *a priori*:
- moderado m = 1 / 2 / 4 %;
- extremo e = 3 / 5 / 10 % (los del bloque de riesgo).

**Habilidad en el ajuste** (% de log loss frente a la frecuencia incondicional; positivo = mejor).

| Objetivo | S 5 | S 20 | S 60 | L 5 | L 20 | L 60 |
|---|---|---|---|---|---|---|
| Subida (actual) | −0,86 | −2,84 | −3,98 | −0,03 | −0,56 | +0,82 |
| Subida > deriva histórica | −0,82 | −4,61 | −9,39 | −0,03 | −0,36 | +1,61 |
| Subida > m | +0,17 | −3,00 | −10,63 | +0,95 | +0,97 | +2,34 |
| Caída > m | +1,76 | +1,89 | +1,37 | −0,30 | +0,29 | −0,37 |
| \|r\| > e | +18,52 | +17,12 | +15,17 | +0,98 | −1,46 | −4,18 |
| Caída > e (referencia de producción) | +9,18 | +6,70 | +2,92 | +0,34 | −0,21 | −6,31 |
| Tres escenarios | +3,39 | +1,33 | −4,10 | +0,40 | +0,10 | −1,19 |
| Retorno (Ridge, R² OOS) | −5,95 | −21,05 | −57,03 | −0,13 | −1,58 | −0,08 |
| Retorno / σ̂ | −9,41 | −28,25 | −78,57 | −0,06 | −1,10 | −1,23 |
| Mediana (pérdida *pinball*) | −6,41 | −21,78 | −35,84 | −0,82 | −9,41 | −4,64 |

En L la magnitud se predice mucho peor que en S. El ajuste L (1975-1989) no tiene VIX, y con la regularización
elegida (C = 0,001) la logística apenas usa la volatilidad realizada.

**Decisión.** Regla de §7:
- Holm entre todos los objetivos de cada horizonte, juntando S y L: familias de 7, 6 y 4;
- Δ > 0 en el test;
- correlación < 0,9 con la P(caída fuerte) de producción.

| Clave | Objetivo | Decisión: habilidad | p Holm | Test: habilidad | Corr. con P(caída fuerte) | Recomendado |
|---|---|---|---|---|---|---|
| S 5 | subida > 1 % | +2,78 % | < 0,001 | +2,33 % | 0,81 | **sí** |
| S 5 | caída > 1 % | +1,36 % | 0,004 | +0,60 % | 0,89 | **sí** |
| S 5 | \|r\| > 3 % | +18,33 % | < 0,001 | +15,27 % | 0,92 | no (redundante) |
| S 5 | escenarios | +4,59 % | < 0,001 | +2,84 % | 0,81 | **sí** |
| S 20 | caída > 2 % | −0,29 % | 1,00 | +1,96 % | 0,84 | no |
| S 20 | \|r\| > 5 % | +11,85 % | < 0,001 | +12,72 % | 0,95 | no (redundante) |
| S 20 | escenarios | +2,02 % | 0,136 | +4,20 % | 0,77 | no (p Holm ≥ 0,10) |
| S 60 | caída > 4 % | −4,60 % | 0,21 | +4,47 % | 0,84 | no |
| S 60 | \|r\| > 10 % | +10,14 % | 0,125 | +4,47 % | 0,93 | no |
| L 5 | subida > 1 % | +1,32 % | 0,003 | +1,70 % | 0,87 | **sí** |
| L 5 | \|r\| > 3 % | +13,74 % | < 0,001 | +11,91 % | 0,94 | no (redundante) |
| L 5 | escenarios | +3,15 % | < 0,001 | +1,90 % | 0,81 | **sí** |
| L 20 | subida > 2 % | +0,37 % | 1,00 | +2,08 % | 0,63 | no |
| L 20 | caída > 2 % | +0,23 % | 1,00 | +0,55 % | 0,75 | no |
| L 20 | escenarios | +1,83 % | 0,003 | +2,88 % | 0,65 | **sí** |
| L 60 | subida > 4 % | −1,70 % | 0,35 | +2,82 % | 0,39 | no |
| L 60 | subida > deriva | −2,52 % | 0,125 | +2,85 % | 0,08 | no (empeora en decisión) |

En los escenarios, la correlación se mide con P(r < −m). El Anexo B del preregistro recoge dos correcciones de
ejecución, ambas en la dirección conservadora:
- nota 2: esta correlación se añadió después de la primera ejecución, y no cambió ninguna recomendación;
- nota 5: la familia de Holm se amplió a todo el horizonte, como dice el preregistro, y los escenarios de S a 20
  sesiones perdieron la recomendación (p Holm de 0,068 a 0,136).

**¿Dirección o volatilidad?** Cada objetivo recomendado se reestimó con una sola variable de volatilidad
(`log_rv_20`):

| Salida | Decisión: completo | Decisión: solo `log_rv_20` | Test: completo | Test: solo `log_rv_20` |
|---|---|---|---|---|
| S 5, subida > 1 % | 2,78 % | 1,98 % | 2,33 % | 0,83 % |
| S 5, caída > 1 % | 1,36 % | 1,29 % | 0,60 % | 0,44 % |
| S 5, escenarios | 4,59 % | 3,61 % | 2,84 % | 1,39 % |
| L 5, subida > 1 % | 1,32 % | 1,52 % | 1,70 % | 1,10 % |
| L 5, escenarios | 3,15 % | 2,85 % | 1,90 % | 1,42 % |
| L 20, escenarios | 1,83 % | 1,79 % | 2,88 % | 2,14 % |

**Conclusión de la línea 1.** Los objetivos que mejoran dicen cuánto se moverá el mercado, no hacia dónde:
- P(subida > 1 %) a 5 sesiones sube cuando sube la volatilidad;
- P(caída > 1 %) también sube con ella.

El resto de las variables estructurales (VIX, VRP, curva) añade algo en el test, sobre todo a la P(subida > m) en
S. Como información de riesgo son útiles, pero no sustituyen a la P(subida). Mostrarlas junto a ella, con esa
explicación, es lo que recomienda `ROUND6_FINAL_RECOMMENDATIONS.md`.

## 5. Auditoría *point-in-time* de las fuentes

| Fuente | Historia útil | Fecha de publicación | Revisiones | Tratamiento en el proyecto | Estado |
|---|---|---|---|---|---|
| Yahoo (índices, ETF, futuros, tipos) | 1960-2007 según la serie | cierre del día | No (salvo dividendos de ETF) | Sesión siguiente si cierra después; barra parcial eliminada | Correcto. Futuros continuos con saltos de *roll*, y DXY con cierre posterior |
| Cboe (VIX, SKEW, VIX9D, VIX3M, VVIX) | 1990 / 2006-2011 | 17:30 ET | No | Valor del día si existe a las 09:00 de Madrid; si no, el anterior | Correcto |
| FRED `latest` (DFF, BAA10Y, T10YIE, Baa, Aaa) | 1954-2003 | diaria o fin de mes + 7 días | No | Sesión siguiente; mensuales con retraso de 7 días | Correcto |
| ALFRED (CPI, paro, nóminas, IP, peticiones, NFCI, M2, permisos, Michigan) | 1953-2011 según la *vintage* | `realtime_start` real | Sí | Primera publicación, usable desde la sesión siguiente a `realtime_start` | **Error de cambio de base (§6)**. ICSA solo desde 2009 y NFCI desde 2011 |
| Shiller (CAPE, dividendos, beneficios) | 1871 | sin fecha | Sí (interpolación) | Retraso conservador en meses; NaN si el fichero está desactualizado | Aproximado. Sin uso en producción |
| CFTC COT | 1986 | viernes 15:30 ET (martes + 3 días) | No | +3 días | Pequeña fuga durante los cierres del Gobierno (2013 y 2018-19) |
| FINRA margen | 1997 | ~3ª semana del mes siguiente | No | +50 días | Conservador |
| AAII | 1987 | jueves | No | Sesión siguiente | Correcto |
| EPU diario | 1985 | diario | Posible renormalización | Rachas congeladas → NaN | No verificable *point-in-time* |

**Supervivencia.** El objetivo es el índice ^GSPC, no una cartera de constituyentes, así que no tiene sesgo de
supervivencia. Las variables de amplitud usan ETF e índices, no constituyentes.

## 6. Error de datos: las primeras publicaciones de ALFRED mezclan años base

**Qué pasa.** `output_type=4` devuelve, para cada mes, el valor de su **primera** publicación. Cuando la agencia cambia
el año base (el CPI pasó de 1967 = 100 a 1982-84 = 100 en enero de 1988), los meses publicados antes del cambio
están en la base antigua y los posteriores en la nueva. Una variación interanual calculada sobre esa serie compara
dos bases. En el CPI de 1988, el salto es de −109 puntos logarítmicos (de ~340 a ~115), frente a +0,3 en la serie
revisada.

**Detección** (`r6_pit_fix.detect_rebases`). Se compara el logaritmo del cociente primera publicación / último dato.
Un cambio de base es un salto persistente: la mediana de los 6 meses siguientes frente a la de los 6 anteriores
supera un umbral por serie (5 % en CPI e INDPRO, 1,5 % en PAYEMS, 2,5 % en M2). Las series se descargaron con la API
gratuita de FRED (`fetch_latest`; la clave no se imprime).

| Serie | Cambios de base detectados (mes de la observación) |
|---|---|
| CPIAUCSL | 1988-01 |
| PAYEMS | 1956-05, 1958-11, 1961-10, 1974-11 |
| INDPRO | 1952-06, 1953-10, 1959-12, 1971-07, 1976-06, 1985-06, 1990-03, 1997-01, 2002-11, 2005-10, 2010-06, 2021-05 |
| M2SL | 1983-01, 1996-01 |
| UNRATE, ICSA, PERMIT, UMCSENT | ninguno (no son índices con base) |

**Variables afectadas.** Durante los 12 meses (52 semanas) siguientes a cada cambio en las interanuales, y 3 meses (4
semanas) en las de 3 meses:
- `cpi_yoy`;
- `indpro_yoy`;
- `payems_chg_3m`;
- `m2_yoy`;
- `real_fed_funds` (derivada de `cpi_yoy`).

| Variable | Sesiones a NaN | % del ajuste L | % del ajuste S | % de la decisión S | % del test |
|---|---|---|---|---|---|
| `indpro_yoy` | 2.909 | 13,2 % | 20,0 % | 9,1 % | 17,2 % |
| `cpi_yoy` | 250 | 6,6 % | 0 | 0 | 0 |
| `m2_yoy` | 503 | 6,6 % | 0 | 0 | 0 |
| `payems_chg_3m` | 246 | 1,2 % | 0 | 0 | 0 |
| `real_fed_funds` | 250 | 6,6 % | 0 | 0 | 0 |

**Impacto en producción.** Se reentrenaron *walk-forward* los modelos de producción que usan macro, con las
variables afectadas a NaN:

| Modelo | Decisión 2010-2020: Δ pérdida | p DM | Test: Δ pérdida | p DM | Máx. cambio en la predicción |
|---|---|---|---|---|---|
| Logística, dirección a 20 (producción) | −0,04 % | 0,52 | −0,09 % | 0,14 | 1,1 puntos |
| Logística, dirección a 60 (no en producción) | −0,11 % | 0,34 | −0,28 % | 0,047 | 0,9 puntos |
| Lineal, retorno a 20 | −0,02 % | 0,54 | −0,03 % | 0,51 | 0,06 puntos |
| Lineal, retorno a 60 | −0,04 % | 0,71 | −0,15 % | 0,20 | 0,13 puntos |

**Conclusiones sobre el error.**
- **No invalida resultados anteriores.**
  - La corrección mejora ligeramente todos los modelos, pero ninguna diferencia es significativa en la decisión.
  - Los modelos de producción a 5 y 60 sesiones no usan macro.
  - El efecto (≤ 0,3 % de log loss) es menor que el efecto mínimo detectable de todas las ventanas (0,4-4 %,
    `ROUND6_STATISTICAL_ANALYSIS.md`), así que no puede haber cambiado ninguna decisión basada en significación.
- **Sí distorsiona el análisis univariante en L.** A 60 sesiones, `indpro_yoy` pasa de +2,98 % a +1,83 % de
  habilidad al corregirla, y `real_fed_funds` de −4,10 % a −2,74 %. La "mejor variable" de la auditoría C en L a 60
  era en parte un artefacto.
- **Queda sin corregir:** las revisiones anuales de INDPRO (1,5-3 %) entre la primera publicación y la siguiente.
  Corregirlas bien exige las *vintages* completas (`output_type=1`) y reconstruir la variación interanual con la
  *vintage* vigente en cada fecha. Es una mejora de ingesta, no de modelo, y se recomienda con autorización
  (`ROUND6_FINAL_RECOMMENDATIONS.md`).
- **Producción no se ha tocado.** La corrección solo se aplica en `src/research`.
