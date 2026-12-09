"""Renta fija y depósitos: conversión de tipos, bruto/neto, comisiones e inflación.

Un «3 %» puede significar cosas distintas y el resultado cambia mucho. Por eso la base del tipo es obligatoria:
- "tae": tasa anual equivalente (efectiva, ya incluye la capitalización);
- "tin": tipo nominal anual; con `compounding_per_year` = 0 los intereses se liquidan al vencimiento (interés simple
  sobre el plazo, lo habitual en depósitos a menos de un año); con 1, 2, 4, 12... se capitalizan;
- "periodo": tipo para todo el plazo indicado (p. ej. «un 3 % a seis meses» = 3 % en seis meses);
- "desconocida": no se elige ninguna; se devuelven las tres lecturas para que el usuario aclare.
Si el tipo es bruto se aplica `tax_rate` a los intereses positivos; si ya es neto, no.
"""
from __future__ import annotations

from dataclasses import dataclass

BASES = ("tae", "tin", "periodo", "desconocida")


@dataclass(frozen=True)
class FixedIncomeSpec:
    amount: float
    rate: float                    # en tanto por uno (0.03 = 3 %)
    basis: str                     # tae | tin | periodo | desconocida
    months: float                  # plazo
    compounding_per_year: int = 0  # solo para "tin": 0 = liquidación al vencimiento
    rate_is_net: bool = False      # True si el tipo ya es neto de impuestos
    tax_rate: float = 0.0          # sobre intereses positivos si el tipo es bruto
    fee_annual: float = 0.0        # comisión anual sobre el saldo (tanto por uno)
    inflation_annual: float | None = None


def _validate(s: FixedIncomeSpec) -> None:
    if s.basis not in BASES:
        raise ValueError(f"Base del tipo no válida: {s.basis}. Opciones: {', '.join(BASES)}")
    if s.amount <= 0 or s.months <= 0:
        raise ValueError("El importe y el plazo deben ser positivos")
    if not -0.5 < s.rate < 2:
        raise ValueError("El tipo debe ir en tanto por uno (0,03 = 3 %)")
    if not 0 <= s.tax_rate < 1:
        raise ValueError("El tipo impositivo debe ir en tanto por uno (0,19 = 19 %)")
    if s.basis == "tin" and s.compounding_per_year < 0:
        raise ValueError("compounding_per_year debe ser 0 (al vencimiento) o positivo")


def period_growth(rate: float, basis: str, months: float, compounding_per_year: int = 0) -> float:
    """Factor bruto de crecimiento en el plazo (1,015 = +1,5 %)."""
    years = months / 12
    if basis == "tae":
        return (1 + rate) ** years
    if basis == "tin":
        if compounding_per_year <= 0:
            return 1 + rate * years
        m = compounding_per_year
        return (1 + rate / m) ** (m * years)
    if basis == "periodo":
        return 1 + rate
    raise ValueError("Base no resoluble")


def annual_equivalent(growth: float, months: float) -> float:
    """TAE equivalente a un factor de crecimiento en `months` meses."""
    return growth ** (12 / months) - 1


def _outcome(s: FixedIncomeSpec, basis: str) -> dict:
    years = s.months / 12
    g = period_growth(s.rate, basis, s.months, s.compounding_per_year)
    fee_factor = (1 - s.fee_annual) ** years
    gross_final = s.amount * g * fee_factor
    interest = gross_final - s.amount
    tax = 0.0 if s.rate_is_net else max(interest, 0.0) * s.tax_rate
    net_final = gross_final - tax
    out = {
        "basis": basis,
        "final_gross": round(gross_final, 2),
        "interest_gross": round(interest, 2),
        "tax": round(tax, 2),
        "final_net": round(net_final, 2),
        "return_period_net": net_final / s.amount - 1,
        "tae_gross": annual_equivalent(g * fee_factor, s.months),
        "tae_net": annual_equivalent(net_final / s.amount, s.months),
    }
    if s.inflation_annual is not None:
        infl = (1 + s.inflation_annual) ** years
        out["final_net_real"] = round(net_final / infl, 2)
        out["return_period_net_real"] = net_final / s.amount / infl - 1
        out["tae_net_real"] = annual_equivalent(net_final / s.amount / infl, s.months)
    return out


def evaluate(s: FixedIncomeSpec) -> dict:
    _validate(s)
    notes = []
    if s.rate_is_net:
        notes.append("El tipo se ha tratado como NETO de impuestos.")
    elif s.tax_rate == 0:
        notes.append("No se han aplicado impuestos: el resultado es BRUTO.")
    else:
        notes.append(f"Impuesto del {s.tax_rate * 100:.1f} % sobre los intereses (simplificación: tipo único).")
    if s.inflation_annual is None:
        notes.append("Sin ajuste por inflación: cifras nominales.")
    if s.basis == "desconocida":
        readings = {b: _outcome(s, b) for b in ("tae", "tin", "periodo")}
        return {"ambiguous": True, "readings": readings, "notes": notes + [
            "La base del tipo no está clara. «tae»: tipo anual efectivo; «tin»: nominal anual "
            f"({'liquidación al vencimiento' if s.compounding_per_year <= 0 else f'capitalización {s.compounding_per_year} veces al año'}); "
            "«periodo»: tipo para todo el plazo. Hay que preguntar al usuario cuál es antes de concluir."]}
    res = _outcome(s, s.basis)
    return {"ambiguous": False, "result": res, "notes": notes,
            "effective_annual_rate_net": res["tae_net"], "effective_annual_rate_gross": res["tae_gross"]}
