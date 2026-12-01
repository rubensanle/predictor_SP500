"""Catálogo de variables: metadatos de cada feature (para documentación, la app y la auditoría)."""
from __future__ import annotations

from dataclasses import asdict, dataclass

FAMILY_DESCRIPTIONS = {
    "price": "Retornos pasados y momentum del S&P 500: persistencia (momentum) o reversión de tendencias.",
    "trend": "Medias móviles, cruces, pendientes y posición del precio en su rango anual: régimen de tendencia.",
    "oscillators": "RSI y MACD: sobrecompra/sobreventa y aceleración del precio.",
    "volatility": "Volatilidad realizada, ATR y rangos diarios: el riesgo es persistente y condiciona los retornos.",
    "volume": "Volumen relativo del ETF SPY: intensidad de la participación.",
    "implied_vol_core": "VIX y SKEW: expectativas de volatilidad y de cola del mercado de opciones.",
    "implied_vol_ext": "Estructura temporal de la volatilidad implícita (VIX9D, VIX3M) y VVIX.",
    "rates": "Rendimientos del Tesoro y pendiente de la curva: coste del dinero y ciclo económico.",
    "fx": "Índice dólar (DXY): condiciones financieras globales.",
    "indices": "Rendimiento relativo de Nasdaq 100 y Russell 2000 frente al S&P 500: apetito por riesgo.",
    "calendar": "Efectos de calendario conocidos de antemano (día, mes, fin de mes, vencimientos).",
    "commodities": "Oro, petróleo y cobre/oro: inflación, crecimiento y aversión al riesgo.",
    "credit": "Bonos corporativos frente a Tesoro (HYG, LQD, TIP vs IEF): riesgo de crédito y expectativas de inflación.",
    "breadth": "Equiponderado frente a capitalización (RSP vs SPY): amplitud de la subida sin sesgo de supervivencia.",
    "sectors": "Participación sectorial: % de sectores sobre sus medias y dispersión entre sectores.",
    "events": "Calendario de reuniones programadas del FOMC (deriva previa a los anuncios).",
    "uncertainty": "Índice diario de incertidumbre de política económica (EPU), basado en prensa.",
    "macro": "Macro point-in-time (primera publicación ALFRED): inflación, empleo, actividad, condiciones financieras.",
    "credit_fred": "Spread Baa-Tesoro y breakeven de inflación (FRED, series diarias no revisadas).",
    "positioning": "Posicionamiento: especuladores en futuros del S&P 500 (CFTC COT) y deuda en margen (FINRA).",
    "asia_overnight": "Sesión asiática (Nikkei, ASX, Kospi) posterior al cierre de EE. UU.: disponible al ejecutar el flujo antes de la apertura de Nueva York (nowcast).",
    "sentiment": "Opiniones: sentimiento de inversores particulares (AAII) y previsiones del S&P 500 de economistas (Livingston).",
}


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    family: str
    source: str
    frequency: str
    definition: str
    window: str
    availability: str
    missing: str
    label_es: str  # nombre en lenguaje sencillo para la interfaz

    def to_dict(self) -> dict:
        return asdict(self)


_REGISTRY: dict[str, FeatureSpec] = {}


def register(name: str, family: str, source: str, definition: str, window: str, label_es: str,
             frequency: str = "diaria", availability: str = "cierre de t",
             missing: str = "NaN antes del inicio de la serie; GBM: nativo; lineales: mediana del train") -> str:
    _REGISTRY[name] = FeatureSpec(name, family, source, frequency, definition, window, availability, missing,
                                  label_es)
    return name


def catalog() -> dict[str, FeatureSpec]:
    return dict(_REGISTRY)


def features_for_families(families: list[str], available: list[str] | None = None) -> list[str]:
    names = [n for n, s in _REGISTRY.items() if s.family in families]
    if available is not None:
        names = [n for n in names if n in available]
    return names


def label(name: str) -> str:
    spec = _REGISTRY.get(name)
    return spec.label_es if spec else name
