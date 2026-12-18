from nexo.core import calc, dates
from nexo.core.query import Query
from nexo.core.result import Action, SearchResult
from nexo.core.units import convert, unit_label

ID = "calc"
ICON = "accessories-calculator-symbolic"


class CalculatorProvider:
    id = ID
    slow = False

    async def search(self, query: Query) -> list[SearchResult]:
        if not query.allows("calc"):
            return []
        moment = dates.evaluate(query.text)
        if moment is not None:
            return [self._result("Data", moment.title, moment.expression,
                                 Action("copy", "Copiar", copy_text=moment.copy_text))]
        conversion = convert(query.text)
        if conversion is not None:
            result = conversion.calculation
            unit = unit_label(conversion.target, result.value)
            return [self._result(
                "Conversão", f"{result.display} {unit}", result.expression,
                Action("copy", "Copiar resultado", copy_text=result.plain),
                Action("copy-unit", "Copiar com unidade", copy_text=f"{result.plain} {unit}"),
            )]
        if not (query.scope == "calc" or calc.looks_like_math(query.text)):
            return []
        try:
            result = calc.evaluate(query.text)
        except calc.CalcError:
            return []
        return [self._result(
            "Calculadora", result.display, f"{result.expression} =",
            Action("copy", "Copiar resultado", copy_text=result.plain),
            Action("copy-dotted", "Copiar com ponto decimal", copy_text=result.dotted),
        )]

    @staticmethod
    def _result(category: str, title: str, subtitle: str, *actions: Action) -> SearchResult:
        return SearchResult(
            id="calc:result", provider=ID, category=category, title=title, subtitle=subtitle,
            icon=ICON, score=1.0, actions=actions, kind="calculation",
        )

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        raise ValueError("a calculadora só tem ações de cópia")
