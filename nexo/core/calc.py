import math
import re
from dataclasses import dataclass

MAX_INPUT = 200
MAX_DEPTH = 40
MAX_ABS_EXPONENT = 1000
SIGNIFICANT_DIGITS = 12

FUNCTIONS = {
    "sqrt": math.sqrt, "raiz": math.sqrt, "√": math.sqrt,
    "sin": math.sin, "sen": math.sin, "cos": math.cos, "tan": math.tan, "tg": math.tan,
    "ln": math.log, "log": math.log10, "abs": abs, "exp": math.exp,
}
CONSTANTS = {"pi": math.pi, "π": math.pi, "e": math.e}
_SUPERSCRIPT = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


class CalcError(ValueError):
    pass


@dataclass(frozen=True)
class Calculation:
    expression: str
    value: float

    @property
    def display(self) -> str:
        return format_number(self.value, thousands=True)

    @property
    def plain(self) -> str:
        return format_number(self.value, thousands=False, readable_exponent=False)

    @property
    def dotted(self) -> str:
        return format_number(self.value, thousands=False, decimal=".", readable_exponent=False)


_TOKEN = re.compile(r"\s*(?:(?P<num>\d[\d.,]*)|(?P<name>[a-zA-Zπ√]+)|(?P<op>\*\*|[-+*/^×÷%()]))")


def looks_like_math(text: str) -> bool:
    has_digit_or_const = bool(re.search(r"\d|π|\bpi\b", text))
    has_operator = bool(re.search(r"[-+*/^×÷%()√]|\b(?:" + "|".join(FUNCTIONS) + r")\b", text))
    has_operator = has_operator or bool(re.search(r"\d\s*x\s*\d|\d\s*(?:pi|π)", text))
    return has_digit_or_const and has_operator


def evaluate(text: str) -> Calculation:
    if len(text) > MAX_INPUT:
        raise CalcError("expressão longa demais")
    normalized = re.sub(r"(?<=\d)\s*x\s*(?=\d)", "*", text.strip())
    tokens = _tokenize(normalized)
    parser = _Parser(tokens)
    value = parser.parse()
    if not math.isfinite(value):
        raise CalcError("resultado não finito")
    return Calculation(text.strip(), value)


def _tokenize(text: str) -> list[tuple[str, object]]:
    tokens: list[tuple[str, object]] = []
    pos = 0
    text = text.rstrip()
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m or m.end() == pos:
            raise CalcError(f"caractere inválido na posição {pos}")
        pos = m.end()
        if m.group("num"):
            tokens.append(("num", _parse_number(m.group("num"))))
        elif m.group("name"):
            name = m.group("name").lower()
            if name in FUNCTIONS:
                tokens.append(("func", name))
            elif name in CONSTANTS:
                tokens.append(("num", CONSTANTS[name]))
            else:
                raise CalcError(f"nome desconhecido: {name}")
        else:
            op = {"×": "*", "÷": "/", "**": "^"}.get(m.group("op"), m.group("op"))
            tokens.append(("op", op))
    return tokens


def _parse_number(raw: str) -> float:
    if raw.endswith((",", ".")):
        raise CalcError("número incompleto")
    if "," in raw and "." in raw:
        if raw.rfind(",") < raw.rfind("."):
            raise CalcError("separadores ambíguos")
        raw = raw.replace(".", "").replace(",", ".")
    elif "," in raw:
        if raw.count(",") > 1:
            raise CalcError("separadores ambíguos")
        raw = raw.replace(",", ".")
    elif re.fullmatch(r"[1-9]\d{0,2}(\.\d{3})+", raw):
        # Mesmo formato que a calculadora exibe: 1.250 é mil duzentos e cinquenta.
        raw = raw.replace(".", "")
    elif raw.count(".") > 1:
        raise CalcError("número inválido")
    return float(raw)


class _Parser:
    """
    expr    := term (('+'|'-') term)*
    term    := unary (('*'|'/') unary | unary)*
    unary   := ('-'|'+') unary | power
    power   := postfix ('^' unary)?
    postfix := primary '%'*
    primary := num | func primary | '(' expr ')'
    """

    def __init__(self, tokens) -> None:
        self.tokens = tokens
        self.pos = 0
        self.depth = 0

    def parse(self) -> float:
        if not self.tokens:
            raise CalcError("vazio")
        value = self.expr()
        if self.pos != len(self.tokens):
            raise CalcError("sobrou texto após a expressão")
        return value

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else (None, None)

    def take(self):
        token = self.peek()
        self.pos += 1
        return token

    def enter(self) -> None:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise CalcError("expressão aninhada demais")

    def expr(self) -> float:
        value = self.term()
        while self.peek() in (("op", "+"), ("op", "-")):
            _, op = self.take()
            rhs = self.term()
            value = value + rhs if op == "+" else value - rhs
        return value

    def term(self) -> float:
        value = self.unary()
        while True:
            kind, tok = self.peek()
            if (kind, tok) in (("op", "*"), ("op", "/")):
                self.take()
                rhs = self.unary()
                if tok == "/":
                    if rhs == 0:
                        raise CalcError("divisão por zero")
                    value /= rhs
                else:
                    value *= rhs
            elif kind in ("num", "func") or (kind, tok) == ("op", "("):
                value *= self.unary()
            else:
                return value

    def unary(self) -> float:
        kind, tok = self.peek()
        if (kind, tok) in (("op", "-"), ("op", "+")):
            self.take()
            self.enter()
            try:
                value = self.unary()
            finally:
                self.depth -= 1
            return -value if tok == "-" else value
        return self.power()

    def power(self) -> float:
        base = self.postfix()
        if self.peek() == ("op", "^"):
            self.take()
            self.enter()
            try:
                exponent = self.unary()
            finally:
                self.depth -= 1
            if abs(exponent) > MAX_ABS_EXPONENT:
                raise CalcError("expoente grande demais")
            try:
                return math.pow(base, exponent)
            except (OverflowError, ValueError) as exc:
                raise CalcError("potência inválida") from exc
        return base

    def postfix(self) -> float:
        value = self.primary()
        while self.peek() == ("op", "%"):
            self.take()
            value /= 100
        return value

    def primary(self) -> float:
        kind, tok = self.take()
        if kind == "num":
            return tok
        if kind == "func":
            self.enter()
            try:
                arg = self.primary_or_unary()
            finally:
                self.depth -= 1
            try:
                return float(FUNCTIONS[tok](arg))
            except (ValueError, OverflowError) as exc:
                raise CalcError(f"domínio inválido para {tok}") from exc
        if (kind, tok) == ("op", "("):
            self.enter()
            try:
                value = self.expr()
            finally:
                self.depth -= 1
            if self.take() != ("op", ")"):
                raise CalcError("parêntese não fechado")
            return value
        raise CalcError("expressão incompleta")

    def primary_or_unary(self) -> float:
        if self.peek() == ("op", "-"):
            return self.unary()
        return self.postfix()


def format_number(value: float, thousands: bool, decimal: str = ",",
                  readable_exponent: bool = True) -> str:
    if value == 0:
        return "0"
    if abs(value) >= 1e15 or abs(value) < 1e-9:
        mantissa, exp = f"{value:.{SIGNIFICANT_DIGITS - 1}e}".split("e")
        mantissa = mantissa.rstrip("0").rstrip(".").replace(".", decimal)
        if readable_exponent:
            return f"{mantissa} × 10{str(int(exp)).translate(_SUPERSCRIPT)}"
        return f"{mantissa}e{int(exp)}"
    digits_left = len(str(int(abs(value)))) if abs(value) >= 1 else 1
    decimals = max(SIGNIFICANT_DIGITS - digits_left, 0)
    text = f"{value:.{decimals}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    integer, _, frac = text.partition(".")
    if integer in ("-0", "0") and not frac:
        return "0"
    if thousands:
        sign = "-" if integer.startswith("-") else ""
        digits = integer.lstrip("-")
        groups = []
        while digits:
            groups.insert(0, digits[-3:])
            digits = digits[:-3]
        integer = sign + ".".join(groups)
    return integer + (decimal + frac if frac else "")
