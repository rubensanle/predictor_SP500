# DATA_SOURCES_COMPARISON

Tabla comparativa de todas las fuentes investigadas. Horizonte: 1, 5, 20, 60 sesiones.
Riesgo de look-ahead: B = bajo (dato de mercado al cierre), M = medio (publicación con retraso o revisiones
gestionables), A = alto (revisiones / sin fecha de publicación fiable).

| # | Fuente | Información | Variables construibles | Horizonte útil | Histórico | Frecuencia / latencia | Calidad | Coste | Límites API | Licencia / redistribución | Integración | Look-ahead | Clasificación |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Yahoo ^GSPC | Nivel del S&P 500 OHLCV | Objetivos, momentum, tendencia, osciladores, volatilidad | Todos | 1927 (OHLC fiable desde 1985+) | Diaria / minutos tras cierre | Alta (0 huecos vs calendario NYSE 1990-2026) | Gratis | No publicados; 429 esporádicos | Uso personal; no redistribuir | Fácil | B | **1. MVP** |
| 2 | Yahoo SPY | Volumen del ETF | Volumen relativo | 1-5 | 1993 | Diaria | Alta | Gratis | Idem | Idem | Fácil | B | **1. MVP** |
| 3 | Cboe VIX | Volatilidad implícita 30 d | Nivel, cambios, z-score, prima de volatilidad | Todos | 1990 | Diaria / tarde | Alta (35 fechas fuera de calendario NYSE, OHLC con 47 incoherencias: solo se usa el cierre) | Gratis | Sin límite práctico | Términos Cboe; uso interno | Fácil | B | **1. MVP** |
| 4 | Cboe SKEW | Riesgo de cola | Nivel, cambio | 5-60 | 1990 | Diaria | Media (16 huecos) | Gratis | - | Idem | Fácil | B | **1. MVP** (núcleo) |
| 5 | Cboe VIX9D/VIX3M/VVIX | Estructura temporal de volatilidad | Ratios VIX/VIX3M, VIX9D/VIX, VVIX | 1-20 | 2006-2011 | Diaria | Alta (VVIX 61 huecos iniciales) | Gratis | - | Idem | Fácil | B | 2. Recomendable → evaluada, **no aporta** |
| 6 | Yahoo Tesoro (^IRX/^FVX/^TNX/^TYX) | Rendimientos 3m-30y | Niveles, pendientes, cambios | 20-60 | 1960-1977 | Diaria | Alta (31 sesiones sin mercado de bonos) | Gratis | Idem Yahoo | Idem Yahoo | Fácil | B | **1. MVP** |
| 7 | Yahoo DXY | Dólar | Retornos 20/60 | 20-60 | 1971 | Diaria | Alta | Gratis | Idem | Idem | Fácil | B | **1. MVP** |
| 8 | Yahoo ^NDX, ^RUT | Otros índices | Rendimiento relativo | 5-60 | 1985-1987 | Diaria | Alta | Gratis | Idem | Idem | Fácil | B | **1. MVP** |
| 9 | Yahoo futuros oro/WTI/cobre | Materias primas | Retornos, cobre/oro | 20-60 | 2000 | Diaria | Media (roll de futuros; WTI negativo 20-04-2020; OHLC incoherente en oro/cobre) | Gratis | Idem | Idem | Fácil | B | 2. Recomendable → evaluada, **no aporta** |
| 10 | Yahoo HYG/LQD/IEF/TIP | Crédito e inflación implícita | Rendimientos relativos | 5-60 | 2002-2007 | Diaria | Alta | Gratis | Idem | Idem | Fácil | B | 2. Recomendable → evaluada, **no aporta** |
| 11 | Yahoo RSP | Equiponderado (amplitud sin sesgo) | RSP vs SPY | 5-60 | 2003 | Diaria | Alta | Gratis | Idem | Idem | Fácil | B | 2. Recomendable → evaluada, **no aporta** |
| 12 | Yahoo sectores XL* | Participación sectorial | % sobre SMA50/200, dispersión, defensivos/cíclicos | 5-60 | 1998 | Diaria | Alta | Gratis | Idem | Idem | Fácil | B | 2. Recomendable → evaluada, **no aporta** |
| 13 | Calendario NYSE (exchange_calendars) | Sesiones, festivos, cierres anticipados | Horizontes, fin de mes, víspera de festivo, sesión incompleta | Todos | 1885+ | Conocido de antemano | Alta | Gratis (Apache 2.0) | - | Libre | Fácil | B | **1. MVP** (infraestructura) |
| 14 | Federal Reserve FOMC | Reuniones programadas | Sesiones hasta/desde la decisión | 1-5 | 1994 | Publicado con antelación | Alta (8 reuniones/año verificadas) | Gratis | - | Dominio público | Media (scraping HTML) | B | 3. Experimental → evaluada, **no aporta** |
| 15 | EPU diario | Incertidumbre de política (prensa) | Nivel, cambio, z-score | 5-60 | 1985 | Diaria / t+1 | **Media-baja** (30 valores congelados nov-2026; posibles revisiones) | Gratis | - | Libre con cita | Fácil | M | 3. Experimental → evaluada, **no aporta** |
| 16 | FRED/ALFRED macro (IPC, paro, nóminas, IP, peticiones, NFCI) | Macro con vintages | Inflación, empleo, actividad, condiciones financieras PIT | 20-60 | Primeras publicaciones desde 1950-1973 (semanales desde 2009-2011) | Mensual/semanal / 5-46 días | Alta | Gratis | 120 peticiones/min | Términos FRED | Media | M (gestionado con primera publicación) | 2. Recomendable → **integrada; aporta en modelos lineales a 20-60** |
| 17 | FRED BAA10Y, T10YIE | Spread Baa, breakeven | Niveles, cambios | 20-60 | 1986 / 2003 | Diaria / t+1 | Alta | Gratis | Idem | Idem | Fácil | B | 2. Recomendable → **integrada (familia credit_fred)** |
| 16b | CFTC COT | Posicionamiento de especuladores en futuros S&P 500 | Posición neta/OI, z-score 3 años, cambio 4 semanas | 20-60 | 1986 | Semanal / martes→viernes | Alta | Gratis | - | Dominio público | Media | M (cierres del Gobierno) | 3. Experimental → **integrada; aporta en GBM a 20-60** |
| 16c | FINRA margin debt | Deuda en margen | Crecimiento 3 y 12 meses | 20-60 | 1997 | Mensual / ~3 semanas | Alta | Gratis | - | Uso público | Fácil | M (retraso supuesto de 50 días) | 3. Experimental → **integrada (familia positioning)** |
| 18 | FRED ICE BofA OAS | Spreads HY/IG | - | 5-60 | **Solo 3 años** desde abr-2026 | Diaria | Alta | Gratis | Idem | Copyright ICE, uso interno | Fácil | B | 5. **Descartada** (sin histórico) |
| 19 | fja05680/sp500 | Constituyentes históricos | Pertenencia point-in-time | - | 1996+ | Irregular | Media (derivada de Wikipedia) | Gratis | - | MIT | Media | M | 5. Descartada (sin precios de deslistadas → sesgo de supervivencia) |
| 20 | Cboe put/call (CSV gratuitos) | Volumen opciones put/call | Ratio P/C | 1-5 | 2003-2019 | **Descontinuado** | - | Gratis | - | Términos Cboe | Fácil | B | 5. Descartada (no actualizado) |
| 21 | Opciones SPX/SPY detalladas (Cboe DataShop, OptionMetrics, ORATS) | Superficie de volatilidad, skew, griegas | Skew 25Δ, term structure, flujos | 1-20 | 1996+ (según proveedor) | Diaria/intradía | Alta | **De pago** | Según contrato | Restrictiva | Media-alta | B | 4. **Premium** (primer experimento recomendado) |
| 22 | Breadth sin sesgo (CRSP, Norgate) | Precios de todos los constituyentes | % sobre medias, A/D, máximos/mínimos | 5-60 | 1926+ / 1990+ | Diaria | Alta | **De pago** | - | Restrictiva | Media | B | 4. Premium |
| 23 | Intradía (Polygon, Databento, DataShop) | Barras 1-15 min | Volatilidad realizada intradía, cierre de sesión | 1 | 2000s+ | Intradía | Alta | **De pago** | Según plan | Restrictiva | Alta | B | 4. Premium / experimental |
| 24 | yfinance intradía | Barras 1-15 min | - | 1 | 7-60 días | Intradía | Media | Gratis | Idem | Idem | Fácil | B | 5. Descartada (sin historia) |
| 25 | Fundamentales PIT / consenso (FactSet, I/B/E/S, Compustat) | Beneficios, PER, revisiones | Earnings yield, revisiones | 20-60 | 1980s+ | Mensual | Alta | **De pago** | - | Restrictiva | Alta | M | 4. Premium (baja prioridad) |
| 26 | Shiller ie_data | CAPE, beneficios | Valoración | 60+ | 1871 | Mensual | Media (revisado/interpolado) | Gratis | - | Académica | Media | **A** | 5. Descartada (no PIT; poca señal a ≤ 3 meses) |
| 27 | ISM/PMI | Encuestas empresariales | Sorpresas de actividad | 20-60 | 1948 | Mensual | Alta | Propietario | - | Restrictiva | - | M | 5. Descartada (licencia) |
| 28 | Noticias (RavenPack, Bloomberg) | Titulares con timestamp | Sentimiento | 1-5 | 2000+ | Intradía | Alta | **De pago** | - | Restrictiva | Alta | M | 4. Premium (baja prioridad; ruido) |
| 29 | AAII Sentiment | Encuesta semanal | Alcistas-bajistas | 20-60 | 1987 | Semanal | Media | Gratis/miembros | - | **No clara** | Fácil | M | 5. Descartada (licencia) |
| 30 | Bitcoin (Yahoo) | Cripto | Retornos | - | 2014 | Diaria | Media | Gratis | Idem | Idem | Fácil | B | 5. Descartada (historia corta, sin justificación) |
| 31 | MSCI World (URTH), Dow Jones | Índices | - | - | 2012 / 1992 | Diaria | Alta | Gratis | Idem | Idem | Fácil | B | 5. Descartada (redundantes) |
| 32 | NY Fed GSCPI | Presión en cadenas de suministro | Nivel | 60 | 1997 | Mensual / revisado | Media | Gratis | - | Libre | Fácil | M-A | 5. Descartada (mensual, revisada, señal no esperada a ≤ 3 meses) |

"Evaluada, no aporta" = incorporada al pipeline y sometida a la ablación 2010-2020; la mejora no superó el umbral
de parsimonia (0,25 % de la pérdida de validación), por lo que **no se usa en los modelos de producción**,
aunque su ingesta se mantiene para poder reevaluarla (ver `DATA_SOURCE_SELECTION.md`).
