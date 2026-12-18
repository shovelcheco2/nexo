from dataclasses import dataclass

from nexo.core.text import fold

SCOPE_PREFIXES = {
    "file": "files", "arquivo": "files", "arq": "files",
    "app": "apps",
    "web": "web",
    "calc": "calc",
    "nota": "notes", "note": "notes",
}
SCOPE_CANONICAL = {"files": "file", "apps": "app", "web": "web", "calc": "calc", "notes": "nota"}


@dataclass(frozen=True)
class Query:
    text: str
    folded: str
    tokens: tuple[str, ...]
    scope: str | None

    @property
    def is_empty(self) -> bool:
        return not self.text

    def allows(self, scope: str) -> bool:
        return self.scope is None or self.scope == scope


def with_scope(scope: str | None, text: str) -> str:
    return f"{SCOPE_CANONICAL[scope]}: {text}" if scope else text


def parse(raw: str) -> Query:
    text = raw.strip()
    scope = None
    if text.startswith("="):
        scope, text = "calc", text[1:].strip()
    else:
        head, sep, rest = text.partition(":")
        key = fold(head.strip())
        if sep and key in SCOPE_PREFIXES and " " not in head.strip():
            scope, text = SCOPE_PREFIXES[key], rest.strip()
    folded = " ".join(fold(text).split())
    return Query(text=text, folded=folded, tokens=tuple(folded.split()), scope=scope)
