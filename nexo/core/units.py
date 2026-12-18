import re
from dataclasses import dataclass

from nexo.core.calc import CalcError, Calculation, evaluate
from nexo.core.text import fold

SIGNIFICANT_DIGITS = 6


@dataclass(frozen=True)
class Unit:
    symbol: str
    dimension: str
    factor: float = 1.0
    offset: float = 0.0

    def to_base(self, value: float) -> float:
        return (value + self.offset) * self.factor

    def from_base(self, value: float) -> float:
        return value / self.factor - self.offset


def _units() -> dict[str, Unit]:
    table: dict[str, Unit] = {}

    def add(symbol: str, dimension: str, factor: float, *aliases: str, offset: float = 0.0) -> None:
        unit = Unit(symbol, dimension, factor, offset)
        for name in (symbol, *aliases):
            table[fold(name)] = unit

    add("mm", "comprimento", 0.001, "milimetro", "milimetros")
    add("cm", "comprimento", 0.01, "centimetro", "centimetros")
    add("m", "comprimento", 1, "metro", "metros")
    add("km", "comprimento", 1000, "quilometro", "quilometros")
    add("in", "comprimento", 0.0254, "pol", "polegada", "polegadas", "inch", "inches", '"')
    add("ft", "comprimento", 0.3048, "pe", "pes", "feet", "foot")
    add("yd", "comprimento", 0.9144, "jarda", "jardas", "yard", "yards")
    add("mi", "comprimento", 1609.344, "milha", "milhas", "mile", "miles")

    add("mg", "massa", 0.001, "miligrama", "miligramas")
    add("g", "massa", 1, "grama", "gramas")
    add("kg", "massa", 1000, "quilo", "quilos", "quilograma", "quilogramas")
    add("t", "massa", 1_000_000, "tonelada", "toneladas")
    add("oz", "massa", 28.349523125, "onca", "oncas", "ounce", "ounces")
    add("lb", "massa", 453.59237, "libra", "libras", "pound", "pounds")

    add("ml", "volume", 0.001, "mililitro", "mililitros")
    add("l", "volume", 1, "litro", "litros")
    add("gal", "volume", 3.785411784, "galao", "galoes", "gallon", "gallons")
    add("xícara", "volume", 0.24, "xicara", "xicaras", "cup", "cups")

    add("°C", "temperatura", 1, "c", "celsius", "ºc", offset=273.15)
    add("°F", "temperatura", 5 / 9, "f", "fahrenheit", "ºf", offset=459.67)
    add("K", "temperatura", 1, "kelvin")

    add("km/h", "velocidade", 1 / 3.6, "kmh", "kph")
    add("m/s", "velocidade", 1, "ms")
    add("mph", "velocidade", 0.44704)

    add("s", "tempo", 1, "seg", "segundo", "segundos", "sec")
    add("min", "tempo", 60, "minuto", "minutos")
    add("h", "tempo", 3600, "hora", "horas")
    add("dia", "tempo", 86400, "dias", "d", "day", "days")
    add("semana", "tempo", 604800, "semanas", "week", "weeks")

    add("B", "dados", 1, "byte", "bytes")
    add("KB", "dados", 1e3, "kilobyte", "kilobytes")
    add("MB", "dados", 1e6, "megabyte", "megabytes")
    add("GB", "dados", 1e9, "gigabyte", "gigabytes")
    add("TB", "dados", 1e12, "terabyte", "terabytes")
    add("KiB", "dados", 1024)
    add("MiB", "dados", 1024 ** 2)
    add("GiB", "dados", 1024 ** 3)
    add("TiB", "dados", 1024 ** 4)
    return table


UNITS = _units()

DEFAULT_TARGETS = {
    "km": "mi", "mi": "km", "m": "ft", "ft": "m", "cm": "in", "in": "cm", "mm": "in", "yd": "m",
    "kg": "lb", "lb": "kg", "g": "oz", "oz": "g", "mg": "g", "t": "lb",
    "l": "gal", "gal": "l", "ml": "xícara", "xícara": "ml",
    "°C": "°F", "°F": "°C", "K": "°C",
    "km/h": "mph", "mph": "km/h", "m/s": "km/h",
    "s": "min", "min": "h", "h": "min", "dia": "h", "semana": "dia",
    "B": "KB", "KB": "MB", "MB": "GB", "GB": "MB", "TB": "GB",
    "KiB": "KB", "MiB": "MB", "GiB": "GB", "TiB": "TB",
}

_PLURALS = {"dia": "dias", "semana": "semanas", "xícara": "xícaras"}


def unit_label(unit: Unit, value: float) -> str:
    return _PLURALS.get(unit.symbol, unit.symbol) if abs(value) != 1 else unit.symbol


_UNIT_NAME = r'[a-zA-Zçãõáéíóúâêô°º/"]+'
_PATTERN = re.compile(
    rf"^(?P<amount>.+?)\s*(?P<source>{_UNIT_NAME})"
    rf"(?:\s+(?:em|para|pra|to|in|->|=)\s+(?P<target>{_UNIT_NAME}))?\s*$"
)


@dataclass(frozen=True)
class Conversion:
    amount: float
    source: Unit
    target: Unit
    calculation: Calculation


def convert(text: str) -> Conversion | None:
    m = _PATTERN.match(text.strip())
    if not m:
        return None
    source = UNITS.get(fold(m.group("source")))
    if source is None:
        return None
    target_name = m.group("target")
    if target_name:
        target = UNITS.get(fold(target_name))
    else:
        target = UNITS.get(fold(DEFAULT_TARGETS.get(source.symbol, "")))
    if target is None or target.dimension != source.dimension or target is source:
        return None
    amount_text = m.group("amount").strip()
    if not re.search(r"\d", amount_text):
        return None
    try:
        amount = evaluate(amount_text).value
    except CalcError:
        return None
    value = float(f"{target.from_base(source.to_base(amount)):.{SIGNIFICANT_DIGITS}g}")
    expression = f"{Calculation('', amount).display} {unit_label(source, amount)} ="
    return Conversion(amount, source, target, Calculation(expression, value))
