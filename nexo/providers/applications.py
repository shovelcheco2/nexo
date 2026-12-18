from dataclasses import dataclass

from gi.repository import Gio

from nexo import APP_ID
from nexo.core.query import Query
from nexo.core.ranking import best_match
from nexo.core.result import Action, SearchResult

ID = "apps"
CATEGORY = "Aplicativos"
LIMIT = 6


@dataclass(frozen=True)
class AppPayload:
    desktop_id: str


@dataclass(frozen=True)
class AppEntry:
    desktop_id: str
    name: str
    subtitle: str
    icon: str | None
    secondary: tuple[str, ...]
    desktop_actions: tuple[tuple[str, str], ...]


def entry_from_appinfo(info: Gio.AppInfo) -> AppEntry | None:
    desktop_id = info.get_id()
    if not desktop_id or not info.should_show() or desktop_id == f"{APP_ID}.desktop":
        return None
    name = info.get_display_name() or info.get_name()
    if not name:
        return None
    generic = info.get_generic_name() if isinstance(info, Gio.DesktopAppInfo) else None
    keywords = tuple(info.get_keywords() or ()) if isinstance(info, Gio.DesktopAppInfo) else ()
    # Sem o executável: web apps do navegador compartilham o mesmo.
    secondary = tuple(s for s in (*keywords, generic or "") if s)
    actions: tuple[tuple[str, str], ...] = ()
    if isinstance(info, Gio.DesktopAppInfo):
        actions = tuple((a, info.get_action_name(a)) for a in info.list_actions() if info.get_action_name(a))
    icon = info.get_icon()
    return AppEntry(
        desktop_id=desktop_id,
        name=name,
        subtitle=generic or info.get_description() or "",
        icon=icon.to_string() if icon else None,
        secondary=secondary,
        desktop_actions=actions,
    )


def build_result(entry: AppEntry, score: float, positions: tuple[int, ...] = ()) -> SearchResult:
    actions = (Action("open", "Abrir"),) + tuple(
        Action(f"desktop-action:{name}", label) for name, label in entry.desktop_actions
    )
    return SearchResult(
        id=f"app:{entry.desktop_id}",
        provider=ID,
        category=CATEGORY,
        title=entry.name,
        subtitle=entry.subtitle,
        icon=entry.icon,
        score=score,
        actions=actions,
        payload=AppPayload(entry.desktop_id),
        highlight=positions,
    )


def rank_entries(entries: list[AppEntry], query: Query, limit: int = LIMIT) -> list[SearchResult]:
    results = []
    for entry in entries:
        m = best_match(query.folded, entry.name, entry.secondary)
        if m is not None:
            results.append(build_result(entry, m.score, m.positions))
    results.sort(key=lambda r: (-r.score, r.title.casefold()))
    return results[:limit]


class ApplicationsProvider:
    id = ID
    slow = False

    def __init__(self) -> None:
        self._entries: list[AppEntry] | None = None
        self._monitor = Gio.AppInfoMonitor.get()
        self._monitor.connect("changed", self._on_changed)

    def _on_changed(self, _monitor) -> None:
        self._entries = None

    def preload(self) -> None:
        self._load()

    def _load(self) -> list[AppEntry]:
        if self._entries is None:
            entries = (entry_from_appinfo(info) for info in Gio.AppInfo.get_all())
            self._entries = [e for e in entries if e is not None]
        return self._entries

    async def search(self, query: Query) -> list[SearchResult]:
        if not query.allows("apps"):
            return []
        return rank_entries(self._load(), query)

    async def resolve(self, result_id: str) -> SearchResult | None:
        desktop_id = result_id.removeprefix("app:")
        entry = next((e for e in self._load() if e.desktop_id == desktop_id), None)
        return build_result(entry, 0.0) if entry else None

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        payload: AppPayload = result.payload
        info = Gio.DesktopAppInfo.new(payload.desktop_id)
        if info is None:
            raise RuntimeError("O aplicativo não está mais instalado.")
        if action.id == "open":
            await info.launch_uris_async([], context)
        elif action.id.startswith("desktop-action:"):
            info.launch_action(action.id.removeprefix("desktop-action:"), context)
        else:
            raise ValueError(f"ação desconhecida: {action.id}")
