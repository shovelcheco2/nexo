import asyncio

from nexo.core.engine import Engine, merge
from nexo.core.result import TOP_HIT_TITLE, Action, SearchResult, group


def result(rid, score, category="Apps", **kw):
    return SearchResult(id=rid, provider="t", category=category, title=rid, subtitle="",
                        icon=None, score=score, actions=(Action("open", "Abrir"),), **kw)


class FakeProvider:
    def __init__(self, name, delay, results, fail=False):
        self.id, self.delay, self.results, self.fail = name, delay, results, fail
        self.slow = delay > 0
        self.cancelled = False

    async def search(self, query):
        try:
            await asyncio.sleep(self.delay)
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        if self.fail:
            raise RuntimeError("boom")
        return [r for r in self.results if query.folded in r.id]

    async def activate(self, result, action, context):
        pass


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


def test_merge_dedupes_and_orders_stably():
    a = [result("x", 0.5), result("b", 0.9)]
    b = [result("x", 0.7), result("a", 0.9)]
    merged = merge([a, b])
    assert [r.id for r in merged] == ["a", "b", "x"]
    assert merged[2].score == 0.7


def test_pinned_results_always_last():
    merged = merge([[result("web", 0.01, pinned_last=True), result("app", 0.3)]])
    assert [r.id for r in merged] == ["app", "web"]


def test_group_top_hit_and_sections():
    sections = group([result("a", 0.95), result("b", 0.8, "Arquivos"), result("c", 0.5),
                      result("w", 0.01, "Web", pinned_last=True)])
    assert [s.title for s in sections] == [TOP_HIT_TITLE, "Arquivos", "Apps", "Web"]


def test_partial_results_then_final_and_stale_generations_ignored():
    async def scenario():
        updates = []
        fast = FakeProvider("fast", 0.0, [result("abc", 0.9)])
        slow = FakeProvider("slow", 0.05, [result("abd", 0.8)])
        broken = FakeProvider("broken", 0.0, [], fail=True)
        engine = Engine([fast, slow, broken], lambda g, rs, final: updates.append((g, [r.id for r in rs], final)),
                        debounce_s=0)
        engine.search("ab")
        await asyncio.sleep(0.01)
        engine.search("abd")
        await asyncio.sleep(0.2)
        return engine, slow, updates

    engine, slow, updates = run(scenario())
    finals = [u for u in updates if u[2]]
    assert finals[-1] == (engine.generation, ["abd"], True)
    assert all(g == engine.generation for g, _, final in updates if final)
    assert slow.cancelled
    assert any(not final for _, _, final in updates)


def test_empty_query_clears_without_calling_providers():
    async def scenario():
        updates = []
        p = FakeProvider("p", 0, [result("a", 1)])
        engine = Engine([p], lambda g, rs, final: updates.append((rs, final)), debounce_s=0)
        engine.search("   ")
        await asyncio.sleep(0.01)
        return updates
    assert run(scenario()) == [([], True)]


def test_history_boost_reorders_but_never_beats_exact(tmp_path):
    from nexo.core.history import History
    from nexo.core.ranking import EXACT

    async def scenario(history):
        done = asyncio.get_event_loop().create_future()
        p = FakeProvider("p", 0, [result("fa", 0.8), result("fb", 0.82), result("f", EXACT)])
        engine = Engine([p], lambda g, rs, final: final and not done.done() and done.set_result(rs),
                        history=history, debounce_s=0)
        engine.search("f")
        return await done

    history = History(str(tmp_path / "h.db"))
    for _ in range(5):
        history.record("p", "fa", "f")
    ids = [r.id for r in run(scenario(history))]
    assert ids == ["f", "fa", "fb"]


def test_empty_query_shows_favorites_then_recents(tmp_path):
    from nexo.core.history import History

    class Resolving(FakeProvider):
        async def resolve(self, rid):
            return result(rid, 0.0)

    async def scenario(history):
        done = asyncio.get_event_loop().create_future()
        engine = Engine([Resolving("p", 0, [])], lambda g, rs, final: final and done.set_result(rs),
                        history=history, debounce_s=0)
        engine.search("")
        return await done

    history = History(str(tmp_path / "h.db"))
    history.record("p", "a", "")
    history.record("p", "b", "")
    history.set_favorite("p", "b", True)
    rs = run(scenario(history))
    assert [(r.category, r.id) for r in rs] == [("Favoritos", "b"), ("Recentes", "a")]
