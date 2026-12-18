import os

from gi.repository import Gio, GLib

from nexo.core.query import Query
from nexo.core.result import Action, SearchResult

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


class NotesProvider:
    id = ID
    slow = False

    def __init__(self) -> None:
        self._noteplain = Gio.DesktopAppInfo.new(NOTEPLAIN)

    async def search(self, query: Query) -> list[SearchResult]:
        if query.scope != "notes" or not query.text:
            return []
        actions = [Action("create", "Criar nota")]
        if self._noteplain is not None:
            actions.append(Action("create-open", "Criar e abrir o NotePlain", shortcut="Ctrl+↵"))
        return [SearchResult(
            id="notes:new", provider=ID, category=CATEGORY,
            title=f"Criar nota “{note_stem(query.text)}”", subtitle="~/Notes",
            icon="noteplain" if self._noteplain else "document-new-symbolic",
            score=1.0, actions=tuple(actions), payload=query.text,
        )]

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        if action.id not in ("create", "create-open"):
            raise ValueError(f"ação desconhecida: {action.id}")
        create_note(notes_dir(), result.payload)
        if action.id == "create-open":
            self._noteplain.launch([], context)
