"""Biblioteca base compartida: filosofías de inversión documentadas, PARAFRASEADAS, con referencia a la obra.

Reglas: ninguna frase es una cita textual (se indica en cada documento); solo se recogen ideas ampliamente
documentadas en la obra citada; cada filosofía incluye cómo se aplica a invertir en el S&P 500 y sus límites o
críticas. Antes de citar literalmente a un autor hay que comprobarlo en la fuente original.
"""
from __future__ import annotations

from src.knowledge import library

BASE_VERSION = "2026-12-08"
NOTE = ("Paráfrasis de ideas documentadas en la obra citada; no son citas textuales. Antes de citar literalmente, "
        "comprobar en la fuente original.")

ENTRIES: list[dict] = [
    {"title": "Benjamin Graham: margen de seguridad, «Mr. Market» e inversor defensivo",
     "author": "Benjamin Graham", "source_name": "The Intelligent Investor (1949; ed. revisada 1973); "
     "Security Analysis (1934, con David Dodd)", "published_at": "1973", "doc_type": "libro",
     "tags": ["value", "margen de seguridad", "asignación de activos"],
     "text": """Ideas principales:
- Distingue inversión de especulación: invertir exige un análisis riguroso, proteger el capital y aspirar a una rentabilidad adecuada; lo demás es especular.
- Margen de seguridad: comprar solo cuando el precio queda claramente por debajo de una estimación prudente del valor, para que los errores de análisis o la mala suerte no causen pérdidas graves.
- Alegoría de «Mr. Market»: el mercado es un socio de humor cambiante que cada día ofrece un precio; el inversor puede ignorarlo o aprovecharlo, pero no debe dejar que su ánimo dicte las decisiones.
- Inversor defensivo: reparte entre acciones de calidad diversificadas y bonos de alta calidad, con una proporción de acciones que nunca baja del 25 % ni supera el 75 %, y un 50/50 como punto de partida; rebalancear cuando se desvía.
Aplicación al S&P 500: una cartera defensiva puede usar un fondo indexado como parte de renta variable y fijar de antemano la proporción y la regla de rebalanceo, en lugar de reaccionar a las noticias.
Límites y críticas: sus filtros cuantitativos se pensaron para otro mercado; el estilo value puede pasar años por detrás del índice; el margen de seguridad depende de estimar bien el valor, lo que es difícil."""},
    {"title": "Warren Buffett: horizonte largo, círculo de competencia y fondos indexados de bajo coste",
     "author": "Warren Buffett", "source_name": "Cartas anuales a los accionistas de Berkshire Hathaway (desde 1965; "
     "en especial las de 2013, 2016 y 2017)", "url": "https://www.berkshirehathaway.com/letters/letters.html",
     "published_at": "2017", "doc_type": "carta_inversor", "tags": ["largo plazo", "indexación", "calidad"],
     "text": """Ideas principales:
- Comprar participaciones en buenos negocios a precios razonables y mantenerlas mucho tiempo; el precio a corto plazo importa menos que la evolución del negocio.
- Círculo de competencia: invertir solo en lo que se entiende y reconocer los propios límites.
- Para la mayoría de inversores no profesionales recomienda un fondo indexado del S&P 500 de muy bajo coste. En la carta de 2013 describe las instrucciones para el fideicomiso de su esposa: 10 % en bonos del Estado a corto plazo y 90 % en un fondo indexado del S&P 500 de muy bajo coste.
- Apuesta a diez años (2008-2017) entre un fondo indexado del S&P 500 y una selección de fondos de fondos de cobertura: ganó el indexado; lo explica en la carta de 2017 como ejemplo del efecto de las comisiones.
Aplicación al S&P 500: invertir de forma periódica en un indexado barato y no venderlo por el miedo de los periodos de caída.
Límites y críticas: su propia trayectoria se basa en selección concentrada, difícil de replicar; recomendar el indexado no implica que convenga a cualquier horizonte o tolerancia al riesgo."""},
    {"title": "John C. Bogle: los costes importan y la indexación captura la rentabilidad del mercado",
     "author": "John C. Bogle", "source_name": "Common Sense on Mutual Funds (1999); The Little Book of Common Sense "
     "Investing (2007)", "published_at": "2007", "doc_type": "libro", "tags": ["costes", "indexación"],
     "text": """Ideas principales:
- Los inversores en conjunto obtienen la rentabilidad del mercado antes de costes; después de comisiones, rotación e impuestos, el inversor medio en fondos activos obtiene menos.
- Un fondo indexado amplio y barato captura casi toda la rentabilidad del mercado al mínimo coste; cada punto de comisión se resta, año tras año, con efecto compuesto.
- Mantener el rumbo: evitar intentar adivinar el momento del mercado y perseguir a los fondos que mejor lo hicieron recientemente.
- Fundó Vanguard (1975) y lanzó uno de los primeros fondos indexados para particulares (1976).
Aplicación al S&P 500: comparar la comisión anual total (TER) y los costes de compraventa; en el simulador se pueden incluir como `ter` y `purchase_cost`.
Límites y críticas: indexar replica también las burbujas y la concentración del índice; un índice ponderado por capitalización concentra peso en las mayores empresas."""},
    {"title": "Burton Malkiel: paseo aleatorio, indexación y disciplina de aportaciones",
     "author": "Burton G. Malkiel", "source_name": "A Random Walk Down Wall Street (1973; numerosas ediciones)",
     "published_at": "1973", "doc_type": "libro", "tags": ["eficiencia", "indexación", "DCA"],
     "text": """Ideas principales:
- A corto plazo los precios se mueven de forma muy difícil de predecir; los gestores profesionales rara vez baten al índice de manera sostenida.
- Recomienda carteras amplias, indexadas y de bajo coste, con una asignación acorde a la edad, los objetivos y la tolerancia al riesgo, y rebalanceo periódico.
- Para quien ahorra de forma regular, invertir cantidades periódicas es una disciplina útil que evita concentrar todo en un mal momento.
Aplicación al S&P 500: aportaciones periódicas (en el simulador, `monthly_contribution`) y no intentar elegir el momento.
Límites y críticas: la eficiencia no es perfecta (hay anomalías documentadas); invertir por tramos una cantidad que ya se tiene no es lo mismo que ahorrar cada mes (véase la investigación sobre inversión única frente a tramos)."""},
    {"title": "Eugene Fama: mercados eficientes y factores de riesgo",
     "author": "Eugene F. Fama", "source_name": "«Efficient Capital Markets: A Review of Theory and Empirical Work», "
     "Journal of Finance (1970); Fama y French, Journal of Finance (1992) y Journal of Financial Economics (1993)",
     "published_at": "1970", "doc_type": "paper", "info_class": "investigacion", "tags": ["eficiencia", "factores"],
     "text": """Ideas principales:
- Hipótesis de los mercados eficientes: los precios incorporan rápidamente la información disponible, por lo que es difícil obtener de forma sistemática rentabilidades superiores ajustadas por riesgo.
- Con Kenneth French documentó que, además del mercado, el tamaño y el valor (precio frente a valor contable) explican parte de las diferencias de rentabilidad entre acciones; lo interpretan sobre todo como compensación por riesgo.
- Premio Nobel de Economía 2013 (compartido con Robert Shiller y Lars Peter Hansen).
Aplicación al S&P 500: humildad ante las predicciones de dirección; el propio modelo de esta aplicación solo muestra ventaja demostrada en plazos cortos y con información que se conoce después del cierre.
Límites y críticas: las finanzas conductuales documentan burbujas y sobrerreacciones; los factores han tenido periodos largos sin premio."""},
    {"title": "Robert Shiller: valoración (CAPE), exuberancia irracional y rentabilidades a largo plazo",
     "author": "Robert J. Shiller", "source_name": "Irrational Exuberance (2000; 3.ª ed. 2015); Campbell y Shiller "
     "(1988, 1998); Narrative Economics (2019)", "published_at": "2015", "doc_type": "libro",
     "info_class": "investigacion", "tags": ["valoración", "CAPE", "burbujas"],
     "text": """Ideas principales:
- El PER ajustado al ciclo (CAPE: precio entre la media de diez años de beneficios reales) ha estado asociado, de media, con la rentabilidad de los diez años siguientes: valoraciones altas, rentabilidades futuras más bajas en promedio, y al revés.
- Esa relación es débil para elegir el momento a corto plazo: el mercado puede seguir caro (o barato) durante años.
- Los mercados pueden alejarse de los fundamentales por dinámicas psicológicas y narrativas que se contagian.
- Premio Nobel de Economía 2013.
Aplicación al S&P 500: la valoración de partida es un dato relevante para expectativas a 10 años, no una señal de compra o venta inmediata.
Límites y críticas: cambios contables, de composición del índice y de tipos de interés alteran la comparación histórica; la muestra de periodos independientes de diez años es pequeña."""},
    {"title": "Howard Marks: pensamiento de segundo nivel, riesgo y ciclos",
     "author": "Howard Marks", "source_name": "Memorandos a clientes de Oaktree (desde 1990); The Most Important Thing "
     "(2011); Mastering the Market Cycle (2018)", "url": "https://www.oaktreecapital.com/insights/memos",
     "published_at": "2018", "doc_type": "libro", "tags": ["riesgo", "ciclos", "psicología"],
     "text": """Ideas principales:
- Pensamiento de segundo nivel: no basta con una opinión correcta; hay que preguntarse qué está ya descontado en el precio y en qué se diferencia la propia visión del consenso.
- El riesgo relevante es la posibilidad de pérdida permanente, no solo la volatilidad; el riesgo es mayor cuando todos lo creen bajo.
- Los mercados se mueven en ciclos y el sentimiento oscila como un péndulo entre la euforia y el pánico; se puede estimar en qué fase se está sin pretender predecir cuándo cambiará.
Aplicación al S&P 500: combinar el contexto (valoración, sentimiento, crédito) con la gestión del riesgo, sin convertirlo en predicciones de fecha.
Límites y críticas: identificar la fase del ciclo es subjetivo y puede llevar a salir del mercado demasiado pronto."""},
    {"title": "Peter Lynch: entender lo que se tiene y no intentar adivinar las correcciones",
     "author": "Peter Lynch", "source_name": "One Up on Wall Street (1989); Beating the Street (1993). Gestor del "
     "fondo Fidelity Magellan (1977-1990)", "published_at": "1989", "doc_type": "libro",
     "tags": ["selección de acciones", "largo plazo"],
     "text": """Ideas principales:
- Invertir en empresas que se entienden y poder explicar en pocas frases por qué se poseen.
- A largo plazo, los beneficios de las empresas son los que impulsan los precios.
- Las correcciones son frecuentes; intentar anticiparlas suele costar más que las propias caídas, porque se pierden las recuperaciones.
Aplicación al S&P 500: aceptar las caídas como parte normal de invertir en bolsa y fijar el horizonte antes de empezar.
Límites y críticas: el enfoque de «invertir en lo que conoces» puede llevar a concentración y sesgo de familiaridad; sus resultados como gestor no son fáciles de replicar."""},
    {"title": "Ray Dalio: diversificar entre entornos económicos y ciclos de deuda",
     "author": "Ray Dalio", "source_name": "Principles (2017); Big Debt Crises (2018); enfoque All Weather de "
     "Bridgewater (1996)", "published_at": "2018", "doc_type": "libro", "tags": ["diversificación", "macro", "deuda"],
     "text": """Ideas principales:
- Las rentabilidades de los activos dependen de si el crecimiento y la inflación sorprenden al alza o a la baja; una cartera robusta equilibra el riesgo entre esos cuatro entornos en lugar de apostar por uno.
- Equilibrar el riesgo (no el capital) entre activos: las acciones dominan el riesgo de una cartera 60/40 aunque sean solo el 60 % del capital.
- Los ciclos de deuda (corto y largo plazo) ayudan a entender las crisis y las respuestas de los bancos centrales.
Aplicación al S&P 500: el índice es un activo de crecimiento; su peso debe decidirse pensando en qué entornos sufre (inflación alta con crecimiento bajo, crisis de deuda).
Límites y críticas: el equilibrio de riesgo usa apalancamiento en bonos y sufrió cuando bonos y acciones cayeron a la vez (por ejemplo, en 2022)."""},
    {"title": "Nassim Taleb: colas gruesas, cisnes negros y humildad ante las predicciones",
     "author": "Nassim Nicholas Taleb", "source_name": "Fooled by Randomness (2001); The Black Swan (2007); "
     "Antifragile (2012)", "published_at": "2007", "doc_type": "libro", "tags": ["riesgo extremo", "colas"],
     "text": """Ideas principales:
- Los sucesos raros y extremos explican una parte desproporcionada de los resultados; los modelos basados en la distribución normal los infravaloran.
- Confundimos suerte con habilidad cuando la muestra es corta; las predicciones precisas en sistemas complejos merecen escepticismo.
- Estrategia «barbell»: combinar una parte muy segura con una parte pequeña expuesta a grandes subidas, evitando el riesgo intermedio mal entendido.
Aplicación al S&P 500: mirar los escenarios extremos (percentiles 5 % y peores, CVaR, estrés) y no solo la mediana; no invertir dinero que no se pueda dejar invertido durante una caída grande.
Límites y críticas: identificar de antemano qué es un «cisne negro» no es posible; la protección permanente contra colas tiene un coste."""},
    {"title": "Kahneman y Tversky: aversión a la pérdida y sesgos en las decisiones de inversión",
     "author": "Daniel Kahneman y Amos Tversky", "source_name": "«Prospect Theory: An Analysis of Decision under "
     "Risk», Econometrica (1979); Kahneman, Thinking, Fast and Slow (2011)", "published_at": "1979",
     "doc_type": "paper", "info_class": "investigacion", "tags": ["finanzas conductuales", "sesgos"],
     "text": """Ideas principales:
- Las pérdidas pesan psicológicamente más que ganancias del mismo tamaño (aversión a la pérdida); las decisiones dependen de cómo se plantea el problema (encuadre) y del punto de referencia.
- Exceso de confianza, sesgo retrospectivo y aversión al arrepentimiento llevan a operar demasiado y a vender en los peores momentos.
Aplicación al S&P 500: decidir con reglas escritas antes de que haya caídas, registrar las decisiones con sus razones (diario de decisiones) y revisarlas después sin juzgar solo por el resultado.
Límites y críticas: la magnitud de los sesgos varía entre personas y contextos; conocerlos no basta para evitarlos."""},
    {"title": "Harry Markowitz: diversificación y frontera eficiente",
     "author": "Harry Markowitz", "source_name": "«Portfolio Selection», Journal of Finance (1952)",
     "published_at": "1952", "doc_type": "paper", "info_class": "investigacion", "tags": ["diversificación"],
     "text": """Ideas principales:
- El riesgo de una cartera depende de las correlaciones entre sus activos, no solo del riesgo de cada uno: combinar activos poco correlacionados reduce el riesgo para una misma rentabilidad esperada.
- Para cada nivel de riesgo existe una combinación con la mayor rentabilidad esperada (frontera eficiente). Premio Nobel de Economía 1990.
Aplicación al S&P 500: el índice ya diversifica entre unas 500 empresas, pero es una sola clase de activo, de un solo país y con concentración sectorial; combinarlo con otros activos cambia el riesgo total.
Límites y críticas: los resultados son muy sensibles a las estimaciones de rentabilidad esperada; las correlaciones aumentan en las crisis."""},
    {"title": "William Sharpe: la aritmética de la gestión activa",
     "author": "William F. Sharpe", "source_name": "«The Arithmetic of Active Management», Financial Analysts "
     "Journal (1991)", "published_at": "1991", "doc_type": "paper", "info_class": "investigacion",
     "tags": ["costes", "gestión activa"],
     "text": """Ideas principales:
- Antes de costes, la rentabilidad media del dinero gestionado activamente es igual a la del mercado, porque en conjunto los gestores activos son el mercado menos la parte indexada.
- Después de costes, la rentabilidad media del dinero gestionado activamente es inferior a la del dinero indexado.
Aplicación al S&P 500: es un argumento contable, no una predicción: para batir al índice de forma sistemática hay que ser mejor que el resto de gestores activos y cubrir los costes extra.
Límites y críticas: algunos gestores pueden batir al mercado; el argumento habla de la media, no de cada gestor."""},
    {"title": "Charles Ellis: invertir como un «juego de perdedores»",
     "author": "Charles D. Ellis", "source_name": "«The Loser's Game», Financial Analysts Journal (1975); "
     "Winning the Loser's Game (1998)", "published_at": "1998", "doc_type": "libro", "tags": ["errores", "política de inversión"],
     "text": """Ideas principales:
- Cuando el mercado lo dominan profesionales bien informados, el resultado depende más de evitar errores que de jugadas brillantes, como en el tenis aficionado.
- La decisión más importante es la política de inversión a largo plazo (qué parte en acciones y cuál en otros activos), mantenida con disciplina.
Aplicación al S&P 500: definir de antemano el objetivo, el horizonte y cuánto se puede tolerar caer, y evitar cambios impulsivos.
Límites y críticas: la analogía simplifica; el peso de cada decisión depende de la situación de cada inversor."""},
    {"title": "Jeremy Siegel: acciones a largo plazo y sus matices",
     "author": "Jeremy J. Siegel", "source_name": "Stocks for the Long Run (1994; ediciones posteriores)",
     "published_at": "1994", "doc_type": "libro", "tags": ["largo plazo", "rentabilidad histórica"],
     "text": """Ideas principales:
- Con sus series históricas de EE. UU. desde comienzos del siglo XIX, las acciones han ofrecido a largo plazo una rentabilidad real superior a la de los bonos y la liquidez, con una variabilidad de los resultados que disminuye al alargar el horizonte.
Aplicación al S&P 500: el horizonte largo es el aliado principal de la renta variable; el simulador muestra cómo se estrecha la probabilidad de pérdida al alargar el plazo con los supuestos elegidos.
Límites y críticas: sesgo de supervivencia (EE. UU. fue un mercado excepcionalmente exitoso); ha habido periodos de más de una década sin rentabilidad real (por ejemplo, entre mediados de los sesenta y principios de los ochenta); la valoración inicial importa."""},
    {"title": "Philip Fisher: crecimiento y conocimiento profundo de la empresa",
     "author": "Philip A. Fisher", "source_name": "Common Stocks and Uncommon Profits (1958)", "published_at": "1958",
     "doc_type": "libro", "tags": ["crecimiento", "análisis cualitativo"],
     "text": """Ideas principales:
- Buscar empresas con capacidad de crecer durante muchos años, buena dirección y ventajas difíciles de copiar, investigando a fondo (clientes, proveedores, competidores).
- Vender rara vez si la tesis sigue intacta.
Aplicación al S&P 500: explica por qué las grandes empresas de crecimiento pesan mucho en el índice; quien invierte en el índice hereda esa concentración.
Límites y críticas: pagar demasiado por el crecimiento esperado puede dar malas rentabilidades aunque la empresa vaya bien."""},
    {"title": "Andrew Lo: hipótesis de los mercados adaptativos",
     "author": "Andrew W. Lo", "source_name": "Adaptive Markets: Financial Evolution at the Speed of Thought (2017)",
     "published_at": "2017", "doc_type": "libro", "info_class": "investigacion", "tags": ["eficiencia", "regímenes"],
     "text": """Ideas principales:
- La eficiencia de los mercados no es fija: cambia con el entorno, la competencia y la psicología de los participantes; las estrategias funcionan durante un tiempo y dejan de hacerlo cuando el entorno cambia.
Aplicación al S&P 500: justifica revisar periódicamente si una relación histórica sigue vigente (como hace el laboratorio de esta aplicación con validación temporal) y desconfiar de reglas fijas.
Límites y críticas: es un marco descriptivo; no indica por sí mismo cuándo cambia el régimen."""},
    {"title": "Investigación de Vanguard: invertir de golpe frente a invertir por tramos",
     "author": "Vanguard Research", "source_name": "«Dollar-cost averaging just means taking risk later» (Vanguard, 2012)",
     "published_at": "2012", "doc_type": "informe", "info_class": "investigacion", "tags": ["DCA", "inversión única"],
     "text": """Ideas principales:
- Con datos históricos de EE. UU., Reino Unido y Australia, invertir una cantidad disponible de una vez obtuvo mejor resultado que repartirla en tramos durante un año aproximadamente dos de cada tres veces, porque de media los mercados suben y el dinero en liquidez rinde menos.
- Invertir por tramos reduce el arrepentimiento si el mercado cae justo después, a cambio de un resultado esperado algo menor: es una decisión sobre el riesgo y la tranquilidad, no una forma de ganar más.
Aplicación al S&P 500: el simulador compara ambas estrategias sobre las mismas trayectorias y da la probabilidad de que una supere a la otra con los supuestos elegidos.
Límites y críticas: resultado histórico medio; depende del tipo de interés de la liquidez, de la valoración y del periodo; el estudio es de 2012."""},
]


def ensure_base_library(engine=None) -> dict:
    """Carga en la biblioteca compartida las entradas que falten (idempotente por huella del contenido)."""
    added = 0
    for e in ENTRIES:
        text = e["text"].strip() + "\n\nReferencia: " + e["source_name"] + ".\n" + NOTE
        res = library.add_document(
            None, e["title"], text, source_name=e["source_name"], url=e.get("url"), author=e["author"],
            published_at=e.get("published_at"), doc_type=e.get("doc_type", "libro"),
            info_class=e.get("info_class", "opinion"), category="inversores", model_utility="contexto",
            summary=None, tags=e.get("tags"), source_reliability_override="alta",
            verification_status="parcialmente_verificada", engine=engine)
        added += int(res.get("created", False))
    return {"version": BASE_VERSION, "entries": len(ENTRIES), "added": added}
