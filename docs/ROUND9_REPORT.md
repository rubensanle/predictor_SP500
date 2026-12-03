# Ronda 9 — 60 sesiones: rango del 80 %, caída fuerte y P(subida) estructural

Fecha: 3 de diciembre de 2026. Documento escrito a mano. Las cifras salen de `reports/experiments/round9/`:
- `tune_results.json` (ajuste);
- `finalists.json` (congelación; huella `1221cb62…90ab`);
- `decision.json` (regla preregistrada);
- `posthoc.json` (por décadas; no decide nada).

Reglas en `ROUND9_PREREGISTRATION.md`. Código: `src/research/r9.py` y `scripts/run_round9.py`. Producción no se ha
tocado.

## Resumen

**Ninguna de las tres líneas cumple la regla. Producción sigue igual.**

| Línea | Ajuste (1975-1989) | Decisión (1990-2020) | Resultado |
|---|---|---|---|
| 1. Rango del 80 % (regresión cuantílica sobre σ̂, `qr_all`) | −1,30 % de *pinball*, cobertura 82,5 % | **−2,78 %** frente al incondicional L, **p 0,19** (efecto mínimo detectable 5,9 %); cobertura 84,5 % | No: falla la significación (condición 2) |
| 2. Caída fuerte (logística sobre log σ̂) | +2,95 % de log loss frente a la frecuencia histórica | — | No pasa el filtro |
| 3. P(subida) estructural (`drift`) | +1,09 % frente a la frecuencia del pliegue (p 0,002) | — | No pasa el filtro |

## 1. Línea 1: rango del 80 % a 60 sesiones

Condiciones de la regla para `r9_range_L` (`decision.json`):

| Condición | Valor | ¿Cumple? |
|---|---|---|
| 1. Mejora a `uncond_L` en 1990-2020 | *pinball* 0,02591 frente a 0,02665 (−2,78 %) | sí |
| 2. p DM con Holm < 0,10 | 0,19 | **no** |
| 3. No empeora a producción en 2010-2020 | 0,02254 frente a 0,02350 (−4,1 %) | sí |
| 5. Cobertura en la decisión 80 % ± 5 | 84,5 % | sí, al límite |
| Veto de test (no se examina al fallar la condición 2) | −1,4 % de *pinball*; cobertura 85,1 % | habría fallado por cobertura |

- **Por décadas** (`posthoc.json`):
  - mejora al incondicional en los 90 (−5,6 %) y en 2010-2020 (−3,8 %);
  - empata en 2000-2009 (0,0 %), donde sí mejora a la producción (−7,2 %, p 0,05) porque la producción cubre solo el
    67,9 %;
  - en el test, −1,2 %.
- **Cobertura.** El rango sigue siendo algo ancho fuera de muestra: 89,2 % en 2010-2020 y 85,1 % en el test. La
  regresión cuantílica no lo corrige, porque la relación entre σ̂ y los cuantiles cambia por décadas: en 2000-2009 el
  18 % de los casos caen por debajo y en 2010-2020 solo el 7 %.

## 2. Líneas 2 y 3

- **Caída fuerte.** El coeficiente de la volatilidad prevista es positivo en todos los pliegues: más volatilidad,
  más caídas. Aun así, con 7 episodios en 1975-1989 la logística pierde frente a la frecuencia histórica.
- **P(subida) estructural.** Empeora de forma significativa a la frecuencia del pliegue, como se esperaba. La
  variante con el tipo sin riesgo es peor todavía (+2,25 %). Es coherente con el cambio de signo, entre décadas, del
  efecto de la volatilidad sobre las subidas.

## 3. Conclusión

- A 60 sesiones, la volatilidad prevista (`har_long`, ronda 8) es lo único que supera la regla.
- El rango condicionado mejora de forma consistente en signo (−2,8 % en la decisión, −4,1 % frente a producción en
  2010-2020, −1,4 % en el test), pero sin potencia suficiente y con una cobertura algo alta.
- La dirección y la caída fuerte a 60 sesiones no mejoran a la frecuencia histórica.
- No se recomiendan más rondas a 60 sesiones con datos gratuitos. El rango condicionado puede revisarse cuando haya
  más datos en vivo.
