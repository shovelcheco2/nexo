from dataclasses import dataclass


@dataclass(frozen=True)
class Action:
    id: str
    label: str
    copy_text: str | None = None
    shortcut: str | None = None


@dataclass(frozen=True)
class SearchResult:
    id: str
    provider: str
    category: str
    title: str
    subtitle: str
    icon: str | None
    score: float
    actions: tuple[Action, ...]
    payload: object = None
    highlight: tuple[int, ...] = ()
    kind: str = "default"
    pinned_last: bool = False

    @property
    def primary_action(self) -> Action:
        return self.actions[0]


@dataclass(frozen=True)
class Section:
    title: str
    results: tuple[SearchResult, ...]


TOP_HIT_TITLE = "Melhor resultado"
TOP_HIT_MIN_SCORE = 0.6


def _by_category(results: list[SearchResult]) -> list[Section]:
    groups: dict[str, list[SearchResult]] = {}
    for r in results:
        groups.setdefault(r.category, []).append(r)
    return [Section(category, tuple(items)) for category, items in groups.items()]


def group(results: list[SearchResult]) -> list[Section]:
    ranked = [r for r in results if not r.pinned_last]
    tail = [r for r in results if r.pinned_last]
    sections: list[Section] = []
    if ranked and ranked[0].score >= TOP_HIT_MIN_SCORE and ranked[0].kind != "calculation":
        sections.append(Section(TOP_HIT_TITLE, (ranked[0],)))
        ranked = ranked[1:]
    return sections + _by_category(ranked) + _by_category(tail)
