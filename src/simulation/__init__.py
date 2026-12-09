"""Motor de simulación de inversiones (Monte Carlo, estrategias, renta fija y escenarios de estrés).

Separado del asistente conversacional: el lenguaje nunca calcula cifras; las herramientas llaman a este motor.
- market_model: parámetros derivados del histórico (GJR-GARCH-t, regímenes, colas, crisis, contexto actual).
- engine: simulación de trayectorias y comparación de estrategias con números aleatorios comunes.
- fixed_income: conversión de tipos (TAE, TIN, tipo del periodo), bruto/neto e inflación.
"""
