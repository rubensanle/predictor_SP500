# Ronda 6 — Recomendaciones finales

Fecha: 2 de diciembre de 2026. Documento escrito a mano. Resume `ROUND6_REPORT.md` y los documentos temáticos. Ninguna
recomendación se ha aplicado: según el preregistro (§6 y §11), los cambios en producción requieren la autorización
del usuario.

## 1. Recomendaciones

| # | Recomendación | Tipo | Evidencia | ¿Requiere autorización? |
|---|---|---|---|---|
| 1 | **Mantener la producción de dirección y retorno**: frecuencia histórica a 5 y 60 sesiones, logística a 20, sin calibrar | Mantener | Ningún finalista cumple §6. Los tres del protocolo S son significativamente peores (`decision.json`) | No (no cambia nada) |
| 2 | Mostrar como **salidas informativas opcionales** las que cumplen §7: P(subida > 1 %), P(caída > 1 %) y los tres escenarios a 5 sesiones, y los escenarios a 20 (protocolo L). Hay que explicar que son sobre todo información de volatilidad | Salida nueva | Cumplen §7 con p Holm ≤ 0,004 y habilidad positiva en el test. Con solo `log_rv_20` conservan el 71-115 % de la habilidad de decisión | Sí: cambia la app, el registro y el flujo diario |
| 3 | No mostrar P(\|r\| > e): es redundante con la P(caída fuerte) | No hacer | Correlación 0,92-0,95 | — |
| 4 | **Conformal de Mondrian a 5 sesiones** solo como candidato a seguimiento en vivo, junto al rango actual | Seguimiento | Mejora al conformal global en decisión y test. Al rango de producción solo lo mejora en el test | Sí, si se guarda en el registro |
| 5 | Reingestar la macro con las ***vintages* completas de ALFRED** para corregir los cambios de base | Corrección de datos | 20 cambios de base en CPI, INDPRO, PAYEMS y M2. Impacto actual ≤ 0,3 % | Sí: toca la ingesta y obliga a reentrenar |
| 6 | Si alguna vez se recalibra un modelo, usar `platt_bayes` (pendiente ≥ 0 y prior escalado por n/h). **Nunca** un Platt sin restricción de signo ni una temperatura sin intercepto | Regla de método | El Platt sin restricción invierte 91 de 120 series la mayoría de los años. La temperatura contrae hacia 0,5 | No (es una regla de investigación) |
| 7 | Mantener la condición 5 (pendiente de calibración > 0) y el veto de test en la regla de futuras rondas | Regla de método | Los tres finalistas S tenían pendiente negativa en la decisión | No |
| 8 | Avisar en la app de que la probabilidad a 20 sesiones es casi la frecuencia histórica | Texto | AUC 0,50 en 2010-2020 y 0,47 en el test | Sí (texto de la app) |

## 2. Resumen ejecutivo: las nueve preguntas

### 1. ¿Qué hemos aprendido que no sabíamos después de la ronda 5?

- **El AUC de 0,698 a 60 sesiones era un artefacto.** El modelo sin calibrar es anti-predictivo de forma estable
  (AUC 0,39) y un calibrador Platt sin restricción de signo lo invirtió. Además, el 0,621 se obtiene solo con el
  nivel medio de cada año.
- **El Platt sin restricciones invierte modelos de forma general**: 104 de 120 series tienen algún año con
  pendiente negativa, y 91 la tienen la mayoría de los años. La temperatura de la ronda 5 contrae hacia 0,5 y no
  hacia la tasa base: en 2010-2020 empeora un 10,95 % a 60 sesiones.
- **El problema principal es el nivel, no la forma.** La tasa de subidas a 60 sesiones pasó del 54,9 % en
  2000-2009 al 75,4 % en 2010-2020. **El efecto de cada régimen cambia de signo de una década a la siguiente.**
- **Los modelos casi constantes son lo óptimo, no un fallo.** La mejor de 75-133 variables no se distingue del
  máximo que produce el azar.
- **La magnitud a 5 sesiones sí se predice**, pero casi toda su información es volatilidad.
- **Hay un error en los datos macro**: las primeras publicaciones de ALFRED mezclan años base. Su impacto es pequeño.
- **La logística de producción a 20 sesiones tampoco discrimina** (AUC 0,50 / 0,47). Funciona como una frecuencia
  histórica.

### 2. ¿Qué experimentos han aportado información nueva?

| Experimento | Qué aportó |
|---|---|
| Auditoría A | Explicación completa del AUC de 0,698 |
| Estudio B (12 calibradores × 40 series × 3 horizontes) | La calibración no puede corregir la no estacionariedad. Detecta la inversión del Platt |
| Auditoría C (nulas por desplazamiento) | Las variables individuales no superan al azar. Coste de estimación frente a la mejora plausible |
| Línea 1 y su descomposición en volatilidad | La magnitud es predecible, y casi toda es volatilidad |
| Tablas de régimen por ventana | Los cambios de signo entre décadas |
| Contraste de H6-P1 en seis ventanas | Refuta el rebote tras caídas como regularidad |
| Auditoría *point-in-time* | El error de los cambios de base de ALFRED |
| Conformal de Mondrian | Mejor cobertura condicional a 5 sesiones que el conformal global |

### 3. ¿Qué modelos mejoran realmente a 5, 20 y 60 sesiones?

**Ninguno, ni en dirección ni en retorno.** Ningún modelo nuevo (estructural, mezcla de expertos, multitarea,
deriva más volatilidad o base adaptativa) supera al mejor baseline ni en la ventana de ajuste. En salidas nuevas
mejoran P(subida > 1 %), P(caída > 1 %) y los escenarios a 5 sesiones, y los escenarios del protocolo L a 20
sesiones. Responden a cuánto se moverá el mercado, no hacia dónde.

### 4. ¿Qué mejoras son estadísticamente significativas?

- **Dirección:** ninguna mejora. Sí hay empeoramientos significativos: `r6_recal_S` a 5, 20 y 60 sesiones
  (+0,42 %, +1,62 % y +7,02 %; p Holm 0,008, 0,080 y < 0,001).
- **Objetivos alternativos:** seis con p Holm entre < 0,001 y 0,004, con habilidad de decisión del 1,3-4,6 % y de
  test del 0,6-2,9 %.
- **Indicadores de confianza:** |p − b| de `r5_zoo` a 60 (p Holm < 0,001 en la decisión). En el test el signo se
  repite, pero sin significación (p 0,45).

### 5. ¿Qué ha mejorado en la calibración y la fiabilidad?

- **Los números no han mejorado**: ningún calibrador supera de forma estable a no calibrar, y la producción ya no
  calibraba.
- **Sí han mejorado las salvaguardas**:
  - pendiente ≥ 0 obligatoria;
  - prior escalado por el tamaño efectivo;
  - condición 5 en la regla de adopción;
  - prohibición de la temperatura sin intercepto.
- Hay tablas de evidencia con intervalos de n efectivo. A 20 sesiones, en el intervalo con más días (60-65 %),
  sube el 65 % de las veces, dentro del IC. En el rango central, la frecuencia observada no crece con la
  probabilidad.
- El conformal de Mondrian mejora la cobertura por tercil de volatilidad a 5 sesiones frente al global.

### 6. ¿Qué variables y regímenes contienen más información?

- **Magnitud:**
  - volatilidad realizada;
  - volatilidad implícita (VIX y SKEW suman unos 6 puntos a la log-volatilidad a 5 y 20 sesiones);
  - curva y crédito en el protocolo largo.
- **Dirección:** ninguna variable ni grupo de forma estable. Añadir grupos empeora en 33 de 36 casos.
- **Regímenes:** el de volatilidad es el que más separa la frecuencia de subidas, pero con signo alterno entre
  décadas (+0,21, −0,18, +0,18 y −0,11 a 60 sesiones). Para el riesgo, el tercil de volatilidad es el régimen útil
  (Mondrian).

### 7. ¿Qué candidatos deberían pasar a una futura fase de producción?

Ninguno de dirección ni de retorno. Con autorización:
1. salidas informativas de magnitud a 5 sesiones (recomendación 2);
2. seguimiento en vivo de Mondrian a 5 sesiones (recomendación 4);
3. corrección de las *vintages* de ALFRED (recomendación 5).

### 8. ¿Qué limitaciones siguen impidiendo mejorar?

1. **Potencia.** Efecto mínimo detectable a 60 sesiones: 3,95 % en S, 2-3,4 % en L y 6,8 % en el test. Las mejoras
   plausibles rondan el 1 %.
2. **No estacionariedad.** Cambian por décadas el nivel de la tasa de subidas y el signo de las relaciones.
3. **Etiquetas solapadas.** 2.769 sesiones de 2010-2020 son solo 46 observaciones independientes a 60 sesiones.
4. **Datos gratuitos.** No hay opciones del SPX con historia larga, amplitud sin sesgo de supervivencia, flujos ni
   PMI *point-in-time*.

### 9. ¿Qué investigarías en la ronda 7?

1. **Más datos independientes antes de más modelos.**
   - La historia diaria de ^GSPC anterior a 1950, como ventana de confirmación nunca vista.
   - Series mensuales de siglo y medio (dividendos, beneficios, tipos), si se autoriza la fuente.
2. **Hipótesis de calendario con fuerte respaldo en la literatura y uno o dos parámetros**: el efecto Halloween
   (noviembre-abril) a 20 y 60 sesiones y el cambio de mes a 5. Hay que evaluarlas con el protocolo largo y
   confirmarlas en una ventana no vista.
3. **Mejorar las salidas de riesgo**, que sí son predecibles: estructura temporal del VIX, Mondrian y rango
   condicional a 60 sesiones.
4. ***Vintages* completas de ALFRED** y repetir la evaluación de la macro.
5. **Seguimiento en vivo**: acumular predicciones evaluadas antes de tomar nuevas decisiones.
