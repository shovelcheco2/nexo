import asyncio
import logging
import time
from collections.abc import Callable
from typing import Protocol

from nexo.core.query import Query, parse
from nexo.core.result import Action, SearchResult

log = logging.getLogger(__name__)

DEBOUNCE_S = 0.09
PROVIDER_TIMEOUT_S = 2.0
MAX_RESULTS = 14
STRONG_SCORE = 0.85
RELATIVE_CUTOFF = 0.5


class Provider(Protocol):
    id: str
    slow: bool

    async def search(self, query: Query) -> list[SearchResult]: ...

    async def activate(self, result: SearchResult, action: Action, context: object) -> None: ...


UpdateCallback = Callable[[int, list[SearchResult], bool], None]


class Engine:
    def __init__(self, providers: list[Provider], on_update: UpdateCallback,
                 debounce_s: float = DEBOUNCE_S, timeout_s: float = PROVIDER_TIMEOUT_S) -> None:
        self._providers = {p.id: p for p in providers}
        self._on_update = on_update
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
        if query.is_empty:
            self._on_update(generation, [], True)
            return generation
        self._task = asyncio.ensure_future(self._run(generation, query))
        return generation

    def cancel(self) -> None:
        self._generation += 1
        if self._task is not None:
            self._task.cancel()
            self._task = None

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        await self._providers[result.provider].activate(result, action, context)

    async def _run(self, generation: int, query: Query) -> None:
        collected: dict[str, list[SearchResult]] = {}
        tasks = {asyncio.ensure_future(self._run_provider(p, query)) for p in self._providers.values()}
        try:
            pending = tasks
            while pending:
                done, pending = await asyncio.wait(pending, return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    provider_id, results = task.result()
                    collected[provider_id] = results
                if generation == self._generation:
                    self._on_update(generation, merge(collected.values()), not pending)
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


def merge(groups) -> list[SearchResult]:
    best: dict[str, SearchResult] = {}
    for results in groups:
        for r in results:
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
