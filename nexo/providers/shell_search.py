import asyncio
import logging
import os
from dataclasses import dataclass

from gi.repository import Gio, GLib

from nexo.core.gio import cancellable
from nexo.core.query import Query
from nexo.core.ranking import match
from nexo.core.result import Action, SearchResult

log = logging.getLogger(__name__)

ID = "shell"
IFACE = "org.gnome.Shell.SearchProvider2"
# Nautilus e Calculadora duplicam providers próprios; Seahorse leva segundos
# para responder.
SKIP_DESKTOP_IDS = {"org.gnome.Nautilus.desktop", "org.gnome.Calculator.desktop",
                    "org.gnome.seahorse.Application.desktop", "seahorse.desktop"}
PER_PROVIDER_LIMIT = 3
CALL_TIMEOUT_MS = 1500
WEIGHTS = {"org.gnome.Settings.desktop": 0.92, "org.gnome.Characters.desktop": 0.4}
DEFAULT_WEIGHT = 0.6
PER_PROVIDER_LIMIT_BY_ID = {"org.gnome.Characters.desktop": 2}


@dataclass(frozen=True)
class ShellProviderInfo:
    desktop_id: str
    bus_name: str
    object_path: str
    app_name: str
    app_icon: str | None


@dataclass(frozen=True)
class ShellPayload:
    bus_name: str
    object_path: str
    result_id: str
    terms: tuple[str, ...]


def discover() -> list[ShellProviderInfo]:
    settings = Gio.Settings.new("org.gnome.desktop.search-providers")
    disabled = set(settings.get_strv("disabled"))
    enabled = set(settings.get_strv("enabled"))
    only_enabled = settings.get_boolean("disable-external")
    found: dict[str, ShellProviderInfo] = {}
    for data_dir in [GLib.get_user_data_dir(), *GLib.get_system_data_dirs()]:
        directory = os.path.join(data_dir, "gnome-shell", "search-providers")
        if not os.path.isdir(directory):
            continue
        for filename in sorted(os.listdir(directory)):
            if not filename.endswith(".ini"):
                continue
            info = _read_ini(os.path.join(directory, filename))
            if info is None or info.desktop_id in found or info.desktop_id in SKIP_DESKTOP_IDS:
                continue
            if info.desktop_id in disabled or (only_enabled and info.desktop_id not in enabled):
                continue
            found[info.desktop_id] = info
    return list(found.values())


def _read_ini(path: str) -> ShellProviderInfo | None:
    keyfile = GLib.KeyFile()
    group = "Shell Search Provider"
    try:
        keyfile.load_from_file(path, GLib.KeyFileFlags.NONE)
        desktop_id = keyfile.get_string(group, "DesktopId")
        bus_name = keyfile.get_string(group, "BusName")
        object_path = keyfile.get_string(group, "ObjectPath")
        version = keyfile.get_integer(group, "Version")
    except GLib.Error:
        return None
    if version < 2:
        return None
    app = Gio.DesktopAppInfo.new(desktop_id)
    if app is None:
        return None
    icon = app.get_icon()
    return ShellProviderInfo(desktop_id, bus_name, object_path, app.get_display_name(),
                             icon.to_string() if icon else None)


def meta_icon(meta: dict) -> str | None:
    if isinstance(meta.get("gicon"), str):
        return meta["gicon"]
    variant = meta.get("icon")
    if isinstance(variant, GLib.Variant):
        icon = Gio.Icon.deserialize(variant)
        if icon is not None:
            try:
                return icon.to_string()
            except Exception:
                return None
    return None


class ShellSearchProvider:
    id = ID
    slow = True

    def __init__(self) -> None:
        self._providers: list[ShellProviderInfo] | None = None
        self._bus: Gio.DBusConnection | None = None

    async def search(self, query: Query) -> list[SearchResult]:
        if query.scope is not None or len(query.folded) < 2:
            return []
        if self._providers is None:
            self._providers = discover()
        if self._bus is None:
            self._bus = await cancellable(Gio.bus_get(Gio.BusType.SESSION))
        terms = tuple(query.text.split())
        groups = await asyncio.gather(*(self._search_one(p, terms, query) for p in self._providers))
        return [r for group in groups for r in group]

    async def _search_one(self, provider: ShellProviderInfo, terms, query: Query) -> list[SearchResult]:
        try:
            reply = await self._call(provider, "GetInitialResultSet", GLib.Variant("(as)", (list(terms),)))
            ids = reply.unpack()[0][:PER_PROVIDER_LIMIT_BY_ID.get(provider.desktop_id, PER_PROVIDER_LIMIT)]
            if not ids:
                return []
            reply = await self._call(provider, "GetResultMetas", GLib.Variant("(as)", (ids,)))
            metas = reply.unpack()[0]
        except GLib.Error as exc:
            log.info("provider de busca %s indisponível: %s", provider.desktop_id, exc.message)
            return []
        results = []
        for rank, meta in enumerate(metas):
            result_id = meta.get("id")
            name = meta.get("name")
            if not result_id or not name:
                continue
            description = meta.get("description") or ""
            m = match(query.folded, name)
            weight = WEIGHTS.get(provider.desktop_id, DEFAULT_WEIGHT)
            if m is None and (dm := match(query.folded, description)) is not None:
                weight *= 0.8
                m_score = dm.score
            elif m is not None:
                m_score = m.score
            elif len(metas) == 1:
                m_score = None
            else:
                continue
            score = m_score * weight - rank * 0.005 if m_score is not None else 0.0
            results.append(SearchResult(
                id=f"shell:{provider.desktop_id}:{result_id}",
                provider=ID,
                category=provider.app_name,
                title=name,
                subtitle=description,
                icon=meta_icon(meta) or provider.app_icon,
                score=score,
                actions=(Action("open", "Abrir"),),
                payload=ShellPayload(provider.bus_name, provider.object_path, result_id, terms),
                highlight=m.positions if m else (),
                pinned_last=m_score is None,
            ))
        return results

    async def _call(self, provider: ShellProviderInfo, method: str, args: GLib.Variant) -> GLib.Variant:
        return await cancellable(self._bus.call(
            provider.bus_name, provider.object_path, IFACE, method, args,
            None, Gio.DBusCallFlags.NONE, CALL_TIMEOUT_MS))

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        payload: ShellPayload = result.payload
        if self._bus is None:
            self._bus = await Gio.bus_get(Gio.BusType.SESSION)
        timestamp = GLib.get_monotonic_time() // 1000 & 0xFFFFFFFF
        await self._bus.call(payload.bus_name, payload.object_path, IFACE, "ActivateResult",
                             GLib.Variant("(sasu)", (payload.result_id, list(payload.terms), timestamp)),
                             None, Gio.DBusCallFlags.NONE, 5000)
