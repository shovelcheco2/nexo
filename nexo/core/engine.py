import asyncio
import dataclasses
import logging
import time
from collections.abc import Callable
from typing import Protocol

from nexo.core.history import History
from nexo.core.query import Query, parse
from nexo.core.ranking import EXACT
from nexo.core.result import Action, SearchResult
from nexo.core.settings import Settings

log = logging.getLogger(__name__)

DEBOUNCE_S = 0.09
PROVIDER_TIMEOUT_S = 2.0
MAX_RESULTS = 14
STRONG_SCORE = 0.85
RELATIVE_CUTOFF = 0.5
RECENT_LIMIT = 5
FAVORITES_TITLE = "Favoritos"
RECENT_TITLE = "Recentes"


class Provider(Protocol):
    id: str
    slow: bool

    async def search(self, query: Query) -> list[SearchResult]: ...

    async def activate(self, result: SearchResult, action: Action, context: object) -> None: ...


class Resolvable(Protocol):
    async def resolve(self, result_id: str) -> SearchResult | None: ...


UpdateCallback = Callable[[int, list[SearchResult], bool], None]


class Engine:
    def __init__(self, providers: list[Provider], on_update: UpdateCallback,
                 history: History | None = None, settings: Settings | None = None,
                 debounce_s: float = DEBOUNCE_S, timeout_s: float = PROVIDER_TIMEOUT_S) -> None:
        self._providers = {p.id: p for p in providers}
        self._on_update = on_update
        self._history = history
        self._settings = settings
        self._query = parse("")
        self._debounce_s = debounce_s
        self._timeout_s = timeout_s
        self._generation = 0
        self._task: asyncio.Task | None = None

    @property
    def generation(self) -> int:
        return self._generation

    def search(self, raw: str) -> int:
        self._generation += 1
        generation = self._generation
        if self._task is not None:
            self._task.cancel()
            self._task = None
        query = parse(raw)
        self._query = query
        if query.is_empty:
            if query.scope is None and self._history is not None:
                self._task = asyncio.ensure_future(self._run_home(generation))
            else:
                self._on_update(generation, [], True)
            return generation
        self._task = asyncio.ensure_future(self._run(generation, query))
        return generation

    def cancel(self) -> None:
        self._generation += 1
        if self._task is not None:
            self._task.cancel()
            self._task = None

    @property
    def learning(self) -> bool:
        return self._history is not None and (self._settings is None or self._settings.learn)

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        await self._providers[result.provider].activate(result, action, context)
        self.record(result)

    def record(self, result: SearchResult) -> None:
        if self.learning and result.kind != "calculation" and not result.pinned_last:
            self._history.record(result.provider, result.id, self._query.folded)

    def can_favorite(self, result: SearchResult) -> bool:
        return self._history is not None and hasattr(self._providers.get(result.provider), "resolve")

    def is_favorite(self, result: SearchResult) -> bool:
        return self._history is not None and self._history.is_favorite(result.id)

    def set_favorite(self, result: SearchResult, favorite: bool) -> None:
        self._history.set_favorite(result.provider, result.id, favorite)

    def forget(self, result: SearchResult) -> None:
        if self._history is not None:
            self._history.forget(result.id)

    def _enabled(self) -> list[Provider]:
        return [p for p in self._providers.values()
                if self._settings is None or self._settings.source_enabled(p.id)]

    async def _run_home(self, generation: int) -> None:
        sections = [(FAVORITES_TITLE, self._history.favorites())]
        if self.learning:
            sections.append((RECENT_TITLE, self._history.recent(RECENT_LIMIT * 3)))
        seen: set[str] = set()
        results: list[SearchResult] = []
        for title, entries in sections:
            found = 0
            for provider_id, result_id in entries:
                provider = self._providers.get(provider_id)
                if result_id in seen or not hasattr(provider, "resolve"):
                    continue
                if title == RECENT_TITLE and found >= RECENT_LIMIT:
                    break
                try:
                    result = await provider.resolve(result_id)
                except Exception:
                    log.exception("provider %s falhou ao resolver item salvo", provider_id)
                    result = None
                if result is None:
                    continue
                seen.add(result_id)
                found += 1
                score = 0.5 - len(results) * 0.001
                results.append(dataclasses.replace(result, category=title, score=score, highlight=()))
        if generation == self._generation:
            self._on_update(generation, results, True)

    async def _run(self, generation: int, query: Query) -> None:
        collected: dict[str, list[SearchResult]] = {}
        tasks = {asyncio.ensure_future(self._run_provider(p, query)) for p in self._enabled()}
        try:
            pending = tasks
            while pending:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    provider_id, results = task.result()
                    collected[provider_id] = results
                if generation == self._generation:
                    self._on_update(generation, merge(collected.values(), self._boost(query)), not pending)
        finally:
            for task in tasks:
                task.cancel()

    async def _run_provider(self, provider: Provider, query: Query) -> tuple[str, list[SearchResult]]:
        started = time.perf_counter()
        try:
            if provider.slow:
                await asyncio.sleep(self._debounce_s)
            results = await asyncio.wait_for(provider.search(query), self._timeout_s)
        except asyncio.CancelledError:
            raise
        except TimeoutError:
            log.warning("provider %s excedeu %.1fs", provider.id, self._timeout_s)
            results = []
        except Exception:
            log.exception("provider %s falhou", provider.id)
            results = []
        log.debug("provider %s: %d resultados em %.1f ms", provider.id, len(results),
                  (time.perf_counter() - started) * 1000)
        return provider.id, results

    def _boost(self, query: Query) -> Callable[[SearchResult], float] | None:
        if not self.learning:
            return None
        history = self._history
        now = time.time()

        def boost(result: SearchResult) -> float:
            if result.pinned_last or result.kind == "calculation" or result.score >= EXACT:
                return result.score
            # O hábito desempata e reordena, mas nunca passa de uma correspondência exata.
            return min(result.score + history.bonus(result.id, query.folded, now), EXACT - 0.001)
        return boost


def merge(groups, boost: Callable[[SearchResult], float] | None = None) -> list[SearchResult]:
    best: dict[str, SearchResult] = {}
    for results in groups:
        for r in results:
            if boost is not None:
                r = dataclasses.replace(r, score=boost(r))
            current = best.get(r.id)
            if current is None or r.score > current.score:
                best[r.id] = r
    ordered = sorted(best.values(), key=lambda r: (r.pinned_last, -r.score, r.title.casefold(), r.id))
    ranked = [r for r in ordered if not r.pinned_last]
    if ranked and ranked[0].score >= STRONG_SCORE:
        floor = ranked[0].score * RELATIVE_CUTOFF
        ranked = [r for r in ranked if r.score >= floor]
    ranked = ranked[:MAX_RESULTS]
    return ranked + [r for r in ordered if r.pinned_last]
