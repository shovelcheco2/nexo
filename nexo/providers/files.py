import asyncio
import logging
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from gi.repository import Gio, GLib

from nexo.core.gio import cancellable
from nexo.core.query import Query
from nexo.core.ranking import match
from nexo.core.result import Action, SearchResult
from nexo.providers.duplex import Duplex
from nexo.providers.notes import CATEGORY as NOTES_CATEGORY, NotePlain, is_note

log = logging.getLogger(__name__)

ID = "files"
CATEGORY_FILES = "Arquivos"
CATEGORY_FOLDERS = "Pastas"
LIMIT = 8
CANDIDATES = 60
SERVICE = "org.freedesktop.LocalSearch3"
FILE_WEIGHT = 0.85
NOISY_PATH = re.compile(
    r"/(?:\.[^/]+|node_modules|site-packages|__pycache__|\.?venv|build|dist|target|Sdk|vendor|snap)/"
)

# O termo vai como parâmetro (-a), nunca interpolado na consulta.
SPARQL = (
    "SELECT ?url ?modified WHERE { GRAPH tracker:FileSystem { "
    "?f fts:match ~term ; nie:url ?url . "
    "OPTIONAL { ?f nfo:fileLastModified ?modified } "
    "} } ORDER BY DESC(fts:rank(?f)) LIMIT " + str(CANDIDATES)
)


@dataclass(frozen=True)
class FilePayload:
    uri: str


def fts_expression(tokens: tuple[str, ...]) -> str | None:
    words = [w for t in tokens for w in re.findall(r"\w+", t)]
    return " ".join(f"{w}*" for w in words) or None


def parse_output(text: str) -> list[tuple[str, str | None]]:
    # URIs são percent-encoded, então a primeira ", " separa as colunas.
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("file://"):
            continue
        uri, _, modified = line.partition(", ")
        rows.append((uri, modified if modified and modified != "(null)" else None))
    return rows


def recency_bonus(modified: str | None, now: float) -> float:
    if not modified:
        return 0.0
    try:
        ts = datetime.fromisoformat(modified.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0
    age_days = max(now - ts, 0) / 86400
    return 0.05 * max(0.0, 1 - age_days / 30)


def display_dir(path: str) -> str:
    home = GLib.get_home_dir()
    parent = GLib.path_get_dirname(path)
    return "~" + parent[len(home):] if parent == home or parent.startswith(home + "/") else parent


def is_noisy(path: str) -> bool:
    return bool(NOISY_PATH.search(path + "/"))


def score_candidates(query: Query, rows, now: float) -> list[tuple[float, str, str, tuple[int, ...]]]:
    scored = []
    for uri, modified in rows:
        gfile = Gio.File.new_for_uri(uri)
        path = gfile.get_path()
        if not path:
            continue
        name = GLib.path_get_basename(path)
        m = match(query.folded, name)
        if m is None:
            continue
        score = m.score * FILE_WEIGHT + recency_bonus(modified, now)
        if is_noisy(path):
            # Pastas de dependências e caches só aparecem quando a busca é só de arquivos.
            if query.scope != "files":
                continue
            score *= 0.6
        scored.append((min(score, 0.99), uri, name, m.positions))
    scored.sort(key=lambda s: (-s[0], s[2].casefold()))
    return scored


def build_result(uri: str, info: Gio.FileInfo, score: float,
                 positions: tuple[int, ...] = (), send: bool = False) -> SearchResult:
    is_dir = info.get_file_type() == Gio.FileType.DIRECTORY
    path = Gio.File.new_for_uri(uri).get_path()
    actions = [
        Action("open", "Abrir"),
        Action("reveal", "Mostrar na pasta", shortcut="Ctrl+↵"),
        Action("copy-path", "Copiar caminho", copy_text=path),
    ]
    if send and not is_dir:
        actions.append(Action("send", "Enviar para o celular"))
    icon = info.get_icon()
    return SearchResult(
        id=f"file:{uri}",
        provider=ID,
        category=CATEGORY_FOLDERS if is_dir else NOTES_CATEGORY if is_note(path) else CATEGORY_FILES,
        title=info.get_display_name()[:-4] if is_note(path) else info.get_display_name(),
        subtitle=display_dir(path),
        icon=icon.to_string() if icon else None,
        score=score,
        actions=tuple(actions),
        payload=FilePayload(uri),
        highlight=positions,
    )


class FilesProvider:
    id = ID
    slow = True

    def __init__(self, noteplain: NotePlain | None = None, duplex: Duplex | None = None) -> None:
        self._noteplain = noteplain
        self._duplex = duplex
        self._program = GLib.find_program_in_path("tinysparql")
        if not self._program:
            log.warning("tinysparql ausente: busca de arquivos desativada")

    async def search(self, query: Query) -> list[SearchResult]:
        if not self._program or not query.allows("files"):
            return []
        if len(query.folded) < 2 and query.scope != "files":
            return []
        expression = fts_expression(query.tokens)
        if expression is None:
            return []
        output = await self._run_query(expression)
        scored = score_candidates(query, parse_output(output), time.time())[:LIMIT]
        infos = await asyncio.gather(*(self._query_info(uri) for _, uri, _, _ in scored))
        send = await self._can_send()
        return [
            build_result(uri, info, score, positions if info.get_display_name() == name else (), send)
            for (score, uri, name, positions), info in zip(scored, infos)
            if info is not None
        ]

    async def resolve(self, result_id: str) -> SearchResult | None:
        uri = result_id.removeprefix("file:")
        info = await self._query_info(uri)
        return build_result(uri, info, 0.0, send=await self._can_send()) if info else None

    async def _can_send(self) -> bool:
        return self._duplex is not None and await self._duplex.present()

    async def _run_query(self, expression: str, sparql: str = SPARQL) -> str:
        proc = Gio.Subprocess.new(
            [self._program, "query", "-b", SERVICE, "-q", sparql, "-a", f"term:s:{expression}"],
            Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE,
        )
        try:
            _ok, stdout, _stderr = await cancellable(proc.communicate_utf8_async(None))
        except asyncio.CancelledError:
            proc.force_exit()
            raise
        if not proc.get_successful():
            log.warning("consulta ao LocalSearch falhou (status %s)", proc.get_exit_status())
            return ""
        return stdout or ""

    async def _query_info(self, uri: str) -> Gio.FileInfo | None:
        try:
            return await cancellable(Gio.File.new_for_uri(uri).query_info_async(
                "standard::display-name,standard::icon,standard::type",
                Gio.FileQueryInfoFlags.NONE, GLib.PRIORITY_DEFAULT))
        except GLib.Error:
            return None

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        payload: FilePayload = result.payload
        if not Gio.File.new_for_uri(payload.uri).query_exists(None):
            raise RuntimeError("O arquivo foi movido ou removido.")
        path = Gio.File.new_for_uri(payload.uri).get_path()
        if action.id == "open" and self._noteplain and path and self._noteplain.handles(path):
            self._noteplain.open(path, context)
        elif action.id == "open":
            await Gio.AppInfo.launch_default_for_uri_async(payload.uri, context)
        elif action.id == "reveal":
            await show_in_file_manager(payload.uri, context)
        elif action.id == "send" and self._duplex:
            await self._duplex.send_files([payload.uri])
        else:
            raise ValueError(f"ação desconhecida: {action.id}")


async def show_in_file_manager(uri: str, context: object) -> None:
    startup_id = ""
    file_manager = Gio.AppInfo.get_default_for_type("inode/directory", False)
    if isinstance(context, Gio.AppLaunchContext) and file_manager is not None:
        startup_id = context.get_startup_notify_id(file_manager, [Gio.File.new_for_uri(uri)]) or ""
    bus = await Gio.bus_get(Gio.BusType.SESSION)
    await bus.call(
        "org.freedesktop.FileManager1", "/org/freedesktop/FileManager1",
        "org.freedesktop.FileManager1", "ShowItems",
        GLib.Variant("(ass)", ([uri], startup_id)), None, Gio.DBusCallFlags.NONE, 5000)
