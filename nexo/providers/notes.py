import os

from gi.repository import Gio, GLib

from nexo.core.query import Query
from nexo.core.result import Action, SearchResult
from nexo.core.settings import Settings

ID = "notes"
CATEGORY = "Notas"
NOTEPLAIN = "NotePlain.desktop"
FORBIDDEN = set('\\/:*?"<>|')
MAX_STEM = 80


def notes_dir() -> str:
    return os.path.join(GLib.get_home_dir(), "Notes")


def is_note(path: str) -> bool:
    return os.path.dirname(path) == notes_dir() and path.lower().endswith(".txt")


def note_stem(title: str) -> str:
    cleaned = "".join(" " if c in FORBIDDEN or ord(c) < 0x20 else c for c in title)
    stem = cleaned.strip().rstrip(". ")[:MAX_STEM]
    return stem or "Sem título"


def create_note(directory: str, text: str) -> str:
    os.makedirs(directory, exist_ok=True)
    stem = note_stem(text)
    candidates = [f"{stem}.txt"] + [f"{stem} ({i}).txt" for i in range(2, 1000)]
    for name in candidates:
        path = os.path.join(directory, name)
        try:
            with open(path, "x", encoding="utf-8") as f:
                f.write(text)
            return path
        except FileExistsError:
            continue
    raise ValueError("nome de nota indisponível")


class NotePlain:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @staticmethod
    def app() -> Gio.DesktopAppInfo | None:
        return Gio.DesktopAppInfo.new(NOTEPLAIN)

    @staticmethod
    def opens_files(app: Gio.DesktopAppInfo) -> bool:
        # O NotePlain passou a receber arquivos na 0.2.0, junto com o %f no .desktop.
        return "%f" in (app.get_commandline() or "").lower()

    def handles(self, path: str) -> bool:
        app = self.app()
        return self._settings.noteplain and is_note(path) and app is not None and self.opens_files(app)

    def open(self, path: str, context: object) -> None:
        self.app().launch([Gio.File.new_for_path(path)], context)


class NotesProvider:
    id = ID
    slow = False

    def __init__(self, noteplain: NotePlain) -> None:
        self._noteplain = noteplain

    async def search(self, query: Query) -> list[SearchResult]:
        if query.scope != "notes" or not query.text:
            return []
        in_noteplain = self._noteplain.handles(os.path.join(notes_dir(), "nota.txt"))
        open_label = "Criar e abrir no NotePlain" if in_noteplain else "Criar e abrir"
        return [SearchResult(
            id="notes:new", provider=ID, category=CATEGORY,
            title=f"Criar nota “{note_stem(query.text)}”", subtitle="~/Notes",
            icon="noteplain" if in_noteplain else "document-new-symbolic",
            score=1.0, payload=query.text,
            actions=(Action("create", "Criar nota"),
                     Action("create-open", open_label, shortcut="Ctrl+↵")),
        )]

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        if action.id not in ("create", "create-open"):
            raise ValueError(f"ação desconhecida: {action.id}")
        path = create_note(notes_dir(), result.payload)
        if action.id != "create-open":
            return
        if self._noteplain.handles(path):
            self._noteplain.open(path, context)
        else:
            await Gio.AppInfo.launch_default_for_uri_async(Gio.File.new_for_path(path).get_uri(), context)
