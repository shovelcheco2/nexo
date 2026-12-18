from collections.abc import Callable
from dataclasses import dataclass

from nexo.core.query import Query
from nexo.core.ranking import best_match
from nexo.core.result import Action, SearchResult

ID = "nexo"


@dataclass(frozen=True)
class Command:
    id: str
    title: str
    keywords: tuple[str, ...]
    icon: str
    run: Callable[[], None]


class CommandsProvider:
    id = ID
    slow = False

    def __init__(self, commands: list[Command]) -> None:
        self._commands = {c.id: c for c in commands}

    async def search(self, query: Query) -> list[SearchResult]:
        if query.scope is not None:
            return []
        results = []
        for command in self._commands.values():
            m = best_match(query.folded, command.title, command.keywords)
            if m is not None:
                results.append(self._result(command, m.score + 0.01, m.positions))
        return results

    async def resolve(self, result_id: str) -> SearchResult | None:
        command = self._commands.get(result_id.removeprefix("nexo:"))
        return self._result(command, 0.0) if command else None

    @staticmethod
    def _result(command: Command, score: float, positions: tuple[int, ...] = ()) -> SearchResult:
        return SearchResult(
            id=f"nexo:{command.id}", provider=ID, category="Nexo", title=command.title,
            subtitle="", icon=command.icon, score=score, actions=(Action("open", "Abrir"),),
            payload=command.id, highlight=positions,
        )

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        self._commands[result.payload].run()
