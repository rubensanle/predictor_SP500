# DATA_SOURCES_RESEARCH

Investigación de fuentes de datos para predecir el S&P 500 a 1, 5, 20 y 60 sesiones.
Fecha de la investigación: 1 de diciembre de 2026. Todas las comprobaciones de disponibilidad se hicieron
**descargando realmente** desde este entorno (no se presupone nada que no se haya probado).

## 1. Método

1. Punto de partida: las fuentes del documento maestro (Yahoo Finance, FRED/ALFRED, Cboe, calendario bursátil,
   datos públicos de mercado) y las ocho categorías adicionales del encargo.
2. Para cada candidata: prueba de acceso real (HTTP/yfinance), profundidad histórica, frecuencia, latencia,
   licencia, riesgo de información futura y coste.
3. Hipótesis de valor por horizonte basada en literatura conocida (momentum y volatilidad persistente,
   prima de riesgo variable, deriva previa al FOMC, spreads de crédito, pendiente de curva), **siempre
   sujeta a validación fuera de muestra**: una fuente solo se mantiene si mejora la validación.
4. Evaluación empírica: ablación por familias en la ventana de validación 2010-2020 (ver
   `docs/VALIDATION_REPORT.md` §4) con la regla de parsimonia de `configs/models.yaml`.

## 2. Pruebas de acceso realizadas (resultado real)

| Fuente | Endpoint probado | Resultado |
|---|---|---|
| Yahoo Finance (yfinance 1.2.0) | 32 tickers | OK. ^GSPC desde 1927, VIX 1990, ETFs sectoriales 1998, crédito 2002-2007, RSP 2003, futuros 2000 |
| Cboe CSV (cdn.cboe.com) | VIX, VIX9D, VIX3M, VIX6M, VVIX, SKEW | OK. VIX 1990, SKEW 1990, VVIX 2006, VIX6M 2008, VIX3M 2009, VIX9D 2011 |
| Cboe put/call ratios | totalpc.csv, equitypc.csv | Descargan, pero el histórico gratuito está **descontinuado** (no se actualiza): inútil en producción |
| FRED (fred.stlouisfed.org, fredgraph.csv) | DGS10, ALFRED UNRATE | **Bloqueado desde esta red** (el servidor cierra la conexión) |
| FRED API (api.stlouisfed.org) | series/observations | **OK con FRED_API_KEY** (configurada el 1-dic-2026): 8 series, primeras publicaciones ALFRED |
| CFTC COT (informe legacy) | deacot1986_2016.zip + deacot{año}.zip | OK: S&P 500 (138741, desde 1986) + E-mini (13874A, desde 1997), 1.945 informes semanales |
| FINRA margin statistics | margin-statistics.xlsx | OK: deuda en margen mensual desde ene-1997 |
| Índices internacionales (Yahoo) | ^GDAXI, ^FTSE, ^N225, ^FCHI, ^GSPTSE, ^AXJO, ^HSI, ^SSMI, ^KS11 | OK: desde 1965-1997 según el índice. El Nikkei, el ASX y el Kospi cierran antes de las 09:00 de Madrid → *nowcast* a 1 sesión |
| AAII Sentiment (2-dic-2026) | sentiment.xls | OK: 2.050 encuestas semanales desde 1987 (requiere `xlrd`). Licencia de AAII: uso interno |
| Livingston Survey | medians.xlsx, hoja SPIF | OK: previsión mediana del S&P 500 a 6 y 12 meses, semestral (72 encuestas con previsión a 12 meses desde 1990) |
| NAAIM Exposure Index | naaim.org | Sin enlace de descarga utilizable (carga dinámica) → no evaluado |
| Opiniones de analistas/brokers | — | Sin histórico gratuito point-in-time (I/B/E/S, FactSet, encuesta BofA: de pago) |
| Intradía desde el OHLC del ^GSPC | Yahoo | Apertura = cierre anterior en el 64-77 % de los días de 1990-2009 → no fiable |
| Federal Reserve FOMC | fomccalendars.htm + fomchistorical{año}.htm | OK. 272 reuniones programadas 1994-2027 (8 por año) |
| Economic Policy Uncertainty | All_Daily_Policy_Data.csv | OK desde 1985. **Detectado**: valor congelado (10,92) del 1 al 30-nov-2026 |
| fja05680/sp500 (GitHub) | constituyentes históricos | OK (lista de altas/bajas), pero sin precios de las empresas excluidas |
| AAII Sentiment | sentiment.xls | Descarga, licencia de miembros no clara → no se usa |
| NY Fed GSCPI | gscpi_data.xlsx | OK, mensual; no evaluado (no prioritario para ≤ 60 sesiones) |
| Shiller (ie_data.xls) | Yale | OK, mensual; datos revisados/interpolados (no point-in-time) |
| Intradía yfinance | 1m/5m/15m | Solo 7-60 días de historia → no entrenable |

## 3. Análisis por categoría

### 3.1 Precio del índice y convención única
- **^GSPC (nivel del índice, retorno de precio)** es la serie objetivo: es lo que el usuario entiende como
  "S&P 500", tiene la historia más larga y no depende de dividendos ni de comisiones del ETF.
- **SPY** se usa solo como fuente de **volumen** (el volumen de ^GSPC en Yahoo es un agregado heterogéneo).
  Diferencias SPX/SPY documentadas en `docs/DATA_DICTIONARY.md`: SPY incluye dividendos en `adj_close`
  (~1,5-2 %/año), cotiza 1/10 del índice y cierra a las 16:00 con el mercado; la comprobación cruzada da
  correlación 0,985 de retornos diarios y 36 días con diferencias > 1 % (días extremos de 2008 y 2020).

### 3.2 Amplitud del mercado (market breadth)
- La amplitud por componentes (% sobre SMA50/200, A/D, nuevos máximos) exige **precios de todos los
  constituyentes históricos, incluidos los excluidos**. Yahoo no ofrece precios de empresas deslistadas:
  calcularla con los miembros actuales introduce **sesgo de supervivencia**. La lista de cambios de
  fja05680/sp500 resuelve la pertenencia, pero no los precios.
- Alternativa sin sesgo implementada: **RSP vs SPY** (equiponderado vs capitalización, desde 2003) y
  **participación sectorial** (% de los 9 sectores SPDR sobre sus medias, dispersión, defensivos vs
  cíclicos, desde 1999).
- Premium recomendado si se quisiera breadth real: base de datos sin sesgo de supervivencia (p. ej. CRSP,
  Norgate, constituyentes de S&P con precios point-in-time). No contratado.

### 3.3 Mercado de opciones
- Gratis y con historia: **VIX** (1990), **SKEW** (1990), estructura temporal **VIX9D/VIX/VIX3M** (2009-2011)
  y **VVIX** (2006). Implementado.
- Put/Call ratio: el histórico gratuito de Cboe está descontinuado → descartado para producción.
- Skew por strikes, superficie de volatilidad y griegas de SPX/SPY: solo de pago (Cboe DataShop, OptionMetrics,
  ORATS…). El documento maestro lo señala como **primer experimento premium**; queda preparado en la propuesta
  de `DATA_SOURCE_SELECTION.md` §5, sin contratar.

### 3.4 Otros índices y activos
- Nasdaq 100 y Russell 2000 (rendimiento relativo vs SPX: apetito por riesgo) → núcleo.
- Dow Jones: redundante con el S&P 500 (correlación muy alta) → descartado.
- MSCI World (URTH desde 2012): el S&P 500 es ~70 % del índice → redundante, historia corta → descartado.
- Tesoro 3m/5y/10y/30y (^IRX, ^FVX, ^TNX, ^TYX) y pendientes → núcleo. Rendimiento 2 años: no disponible en
  Yahoo; en FRED (DGS2) requiere clave; la pendiente 10y-3m cubre la información de ciclo.
- DXY → núcleo. Oro, petróleo, cobre/oro (futuros, desde 2000) → evaluados (familia `commodities`).
- Bitcoin: historia desde 2014 (insuficiente para validar 60 sesiones con varios regímenes) y sin
  justificación teórica para el índice → descartado.
- ETFs sectoriales → evaluados (familia `sectors`).

### 3.5 Crédito y condiciones financieras
- **ICE BofA HY/IG OAS en FRED**: desde abril de 2026 FRED solo publica **3 años** de estas series y son datos
  con copyright de ICE para uso interno ([FRED BAMLH0A0HYM2](https://fred.stlouisfed.org/graph?graph_id=978912)).
  Insuficiente para entrenar → descartado.
- Sustituto de mercado implementado: **HYG/IEF, LQD/IEF y TIP/IEF** (Yahoo, 2002-2007).
- Moody's Baa-10y (BAA10Y, FRED, diaria desde 1986, no se revisa) y breakeven 10 años (T10YIE) → integrados en
  el conector FRED (familia `credit_fred`), pendientes de clave.
- NFCI (Chicago Fed, semanal, revisado) → integrado vía ALFRED, pendiente de clave.

### 3.6 Macroeconomía
- IPC, paro, nóminas, producción industrial, peticiones de desempleo (FRED/ALFRED). El riesgo principal es el
  **sesgo de revisiones**: se implementó la descarga de **primeras publicaciones** (`output_type=4`), con fecha
  real de publicación y uso solo desde la sesión siguiente. Requiere `FRED_API_KEY`.
- PMI/ISM: los datos de ISM son propietarios (no en FRED desde 2016) → descartados.
- Sorpresas macro (consenso vs dato): requieren consenso de analistas (de pago) → descartado.
- Confianza del consumidor (U. Michigan): FRED la publica con retraso por licencia → baja prioridad.

### 3.7 Noticias y sentimiento
- Noticias con timestamps fiables e históricos largos: solo de pago (RavenPack, Bloomberg, Refinitiv) →
  premium, no contratado.
- **EPU diario** (Baker-Bloom-Davis): gratuito desde 1985, basado en prensa. Implementado como experimental.
  Riesgos detectados: publicación con 1 día de retraso (se aplica lag) y **valores congelados/provisionales**
  en noviembre de 2026 (se anulan automáticamente).
- Calendario del FOMC: implementado (deriva previa a los anuncios documentada en la literatura para h = 1).
- Calendario de resultados empresariales point-in-time: de pago → descartado.
- AAII: licencia no clara → descartado.

### 3.8 Datos intradía
- yfinance solo ofrece 7-60 días de barras intradía: imposible entrenar/validar. Proveedores de pago
  (Polygon, Databento, Cboe DataShop) darían historia. Coste y complejidad altos para un beneficio esperado
  bajo en el MVP diario → **experimental premium, no contratado**. El documento maestro lo prioriza como "media".

### 3.9 Fundamentales y estimaciones
- Agregados point-in-time del índice (beneficios, PER adelantado, revisiones) requieren proveedores de pago
  (FactSet, I/B/E/S, Compustat PIT). Shiller CAPE es gratuito pero mensual, revisado e interpolado (no PIT) y la
  literatura muestra poca capacidad fuera de muestra a ≤ 3 meses (Welch y Goyal, 2008) → descartado.

## 4. Licencias (resumen)

| Proveedor | Condición relevante | Consecuencia en el diseño |
|---|---|---|
| Yahoo Finance / yfinance | La API de Yahoo es para uso personal; la licencia Apache de yfinance cubre el código, no los datos ([README yfinance](https://raw.githubusercontent.com/ranaroussi/yfinance/main/README.md)) | Datos brutos y procesados fuera de Git; no se redistribuyen |
| Cboe | Datos del sitio bajo sus términos; DataShop cobra por redistribución externa ([Cboe DataShop](https://datashop.cboe.com/vix-index-eod-calculation-inputs)) | Uso interno; sin redistribución |
| FRED/ALFRED | API gratuita con clave; algunas series con copyright de terceros (ICE) | Solo series sin restricción relevante; clave por variable de entorno |
| Federal Reserve | Información pública del Gobierno de EE. UU. | Sin restricciones prácticas |
| policyuncertainty.com | Descarga libre con cita | Se cita en la documentación |

## 5. Referencias consultadas
- [FRED: series BAMLH0A0HYM2 (ICE BofA HY OAS) — notas de la serie](https://fred.stlouisfed.org/graph?graph_id=978912)
- [FRED API: real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html)
- [FRED API: vintage dates](https://fred.stlouisfed.org/docs/api/fred/series_vintagedates.html)
- [Cboe: VIX historical data](https://www.cboe.com/tradable_products/vix/vix_historical_data/)
- [Cboe DataShop: políticas de datos históricos](https://datashop.cboe.com/vix-index-eod-calculation-inputs)
- [yfinance README](https://raw.githubusercontent.com/ranaroussi/yfinance/main/README.md)
- [Federal Reserve: FOMC calendars](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm)
- [Economic Policy Uncertainty: daily index](https://www.policyuncertainty.com/)
