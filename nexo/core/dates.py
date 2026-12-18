import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta

from nexo.core.text import fold

WEEKDAYS = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira",
            "sexta-feira", "sábado", "domingo")
MONTHS = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
          "agosto", "setembro", "outubro", "novembro", "dezembro")

UNITS = {
    "dia": "days", "dias": "days", "d": "days",
    "semana": "weeks", "semanas": "weeks", "sem": "weeks",
    "mes": "months", "meses": "months",
    "ano": "years", "anos": "years",
}
RELATIVE = {"hoje": 0, "amanha": 1, "ontem": -1}

_DATE = r"(?:hoje|amanha|ontem|\d{1,2}/\d{1,2}(?:/\d{4})?)"
_STEP = r"\s*([+-])\s*(\d{1,4})\s*([a-z]+)"
_ARITH = re.compile(rf"^({_DATE})((?:{_STEP})+)$")
_STEPS = re.compile(_STEP)
_DIFF = re.compile(rf"^({_DATE})\s*-\s*({_DATE})$")
_UNTIL = re.compile(rf"^(?:quantos\s+)?dias\s+(?:ate|para)\s+({_DATE})$")
_BETWEEN = re.compile(rf"^(?:quantos\s+)?dias\s+entre\s+({_DATE})\s+e\s+({_DATE})$")
_FULL = re.compile(r"^\d{1,2}/\d{1,2}/\d{4}$")
_PADDED = re.compile(r"^\d{2}/\d{2}$")
UNIT_LABELS = {"days": ("dia", "dias"), "weeks": ("semana", "semanas"),
               "months": ("mês", "meses"), "years": ("ano", "anos")}


@dataclass(frozen=True)
class DateResult:
    title: str
    expression: str
    copy_text: str


def long_date(d: date) -> str:
    return f"{WEEKDAYS[d.weekday()]}, {d.day} de {MONTHS[d.month - 1]} de {d.year}"


def short_date(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _days(n: int) -> str:
    return "1 dia" if abs(n) == 1 else f"{n} dias"


def _parse_date(token: str, today: date, future: bool = False) -> date | None:
    if token in RELATIVE:
        return today + timedelta(days=RELATIVE[token])
    parts = [int(p) for p in token.split("/")]
    year = parts[2] if len(parts) == 3 else today.year
    try:
        result = date(year, parts[1], parts[0])
    except ValueError:
        return None
    if future and len(parts) == 2 and result < today:
        try:
            result = date(year + 1, parts[1], parts[0])
        except ValueError:
            return None
    return result


def _add_months(d: date, months: int) -> date:
    index = d.year * 12 + d.month - 1 + months
    year, month = divmod(index, 12)
    if not 1 <= year <= 9999:
        raise OverflowError
    day = min(d.day, calendar.monthrange(year, month + 1)[1])
    return date(year, month + 1, day)


def evaluate(text: str, today: date | None = None) -> DateResult | None:
    today = today or date.today()
    folded = " ".join(fold(text).split())
    try:
        return (_arith(folded, today) or _until(folded, today) or _between(folded, today)
                or _diff(folded, today) or _single(folded, today))
    except (OverflowError, ValueError):
        return None


def _arith(folded: str, today: date) -> DateResult | None:
    m = _ARITH.match(folded)
    if not m:
        return None
    start = _parse_date(m.group(1), today)
    if start is None:
        return None
    result = start
    for sign, amount, unit in _STEPS.findall(m.group(2)):
        kind = UNITS.get(unit)
        if kind is None:
            return None
        n = int(amount) * (1 if sign == "+" else -1)
        if kind == "days":
            result += timedelta(days=n)
        elif kind == "weeks":
            result += timedelta(weeks=n)
        elif kind == "months":
            result = _add_months(result, n)
        else:
            result = _add_months(result, 12 * n)
    return DateResult(long_date(result), f"{_label(m.group(1), start)}{_steps_label(m.group(2))} =",
                      short_date(result))


def _until(folded: str, today: date) -> DateResult | None:
    m = _UNTIL.match(folded)
    target = _parse_date(m.group(1), today, future=True) if m else None
    if target is None:
        return None
    n = (target - today).days
    return DateResult(_days(n), f"Até {long_date(target)}", str(n))


def _between(folded: str, today: date) -> DateResult | None:
    m = _BETWEEN.match(folded)
    if not m:
        return None
    a, b = _parse_date(m.group(1), today), _parse_date(m.group(2), today)
    if a is None or b is None:
        return None
    n = abs((b - a).days)
    return DateResult(_days(n), f"Entre {short_date(a)} e {short_date(b)}", str(n))


def _diff(folded: str, today: date) -> DateResult | None:
    m = _DIFF.match(folded)
    # "1/2 - 1/1" é conta; sem ano, só datas escritas como 25/12 contam.
    if not m or not all(_FULL.match(g) or g in RELATIVE or _PADDED.match(g) for g in m.groups()):
        return None
    a, b = _parse_date(m.group(1), today), _parse_date(m.group(2), today)
    if a is None or b is None:
        return None
    n = (a - b).days
    return DateResult(_days(n), f"{short_date(a)} − {short_date(b)} =", str(n))


def _single(folded: str, today: date) -> DateResult | None:
    if not (folded in RELATIVE or _FULL.match(folded)):
        return None
    d = _parse_date(folded, today)
    return DateResult(long_date(d), f"{_label(folded, d)} =", short_date(d)) if d else None


def _label(token: str, d: date) -> str:
    names = {"hoje": "Hoje", "amanha": "Amanhã", "ontem": "Ontem"}
    return names.get(token, short_date(d))


def _steps_label(steps: str) -> str:
    parts = []
    for sign, amount, unit in _STEPS.findall(steps):
        singular, plural = UNIT_LABELS[UNITS[unit]]
        parts.append(f" {'+' if sign == '+' else '−'} {amount} {singular if amount == '1' else plural}")
    return "".join(parts)
