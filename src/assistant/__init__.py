"""Asistente financiero conversacional (docs/ASSISTANT.md).

Módulos:
- db: persistencia (SQLite local o Postgres vía ASSISTANT_DATABASE_URL);
- accounts: cuentas de usuario y autenticación;
- memory: conversaciones y memoria a largo plazo de cada cuenta;
- predictive: conector de solo lectura con el modelo predictivo existente;
- journal: diario de decisiones con instantáneas congeladas;
- research: datos macroeconómicos actualizados (FRED);
- tools: herramientas que el modelo de lenguaje puede invocar (los cálculos viven fuera del lenguaje);
- agent: bucle de conversación con Claude.
"""
