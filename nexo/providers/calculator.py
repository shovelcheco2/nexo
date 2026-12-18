from nexo.core import calc
from nexo.core.query import Query
from nexo.core.result import Action, SearchResult

ID = "calc"
ICON = "accessories-calculator-symbolic"


class CalculatorProvider:
    id = ID
    slow = False

    async def search(self, query: Query) -> list[SearchResult]:
        if not query.allows("calc") or not (query.scope == "calc" or calc.looks_like_math(query.text)):
            return []
        try:
            result = calc.evaluate(query.text)
        except calc.CalcError:
            return []
        return [SearchResult(
            id="calc:result",
            provider=ID,
            category="Calculadora",
            title=result.display,
            subtitle=f"{result.expression} =",
            icon=ICON,
            score=1.0,
            actions=(
                Action("copy", "Copiar resultado", copy_text=result.plain),
                Action("copy-dotted", "Copiar com ponto decimal", copy_text=result.dotted),
            ),
            kind="calculation",
        )]

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        raise ValueError("a calculadora só tem ações de cópia")
