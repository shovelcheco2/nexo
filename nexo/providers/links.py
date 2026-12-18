import re
from dataclasses import dataclass
from urllib.parse import quote_plus, urlsplit

from gi.repository import Gio

from nexo.core.query import Query
from nexo.core.result import Action, SearchResult
from nexo.core.settings import Settings

ID = "links"
SEARCH_ENGINES = {
    "duckduckgo": ("DuckDuckGo", "https://duckduckgo.com/?q={}"),
    "google": ("Google", "https://www.google.com/search?q={}"),
    "brave": ("Brave Search", "https://search.brave.com/search?q={}"),
    "startpage": ("Startpage", "https://www.startpage.com/do/search?query={}"),
    "bing": ("Bing", "https://www.bing.com/search?q={}"),
}
DEFAULT_ENGINE = "duckduckgo"

# Sem esquema, só TLDs conhecidos viram link ("relatorio.pdf" não é site).
_KNOWN_TLDS = {
    "com", "br", "org", "net", "io", "dev", "app", "gov", "edu", "me", "co", "ai",
    "info", "tv", "xyz", "site", "online", "tech", "blog", "news", "pt", "us", "uk",
    "de", "fr", "es", "it", "eu", "jp", "cloud", "social", "page", "gg", "so", "sh",
}
_DOMAIN = re.compile(r"^(?:[a-z0-9-]+\.)+([a-z]{2,24})(?::\d{1,5})?(?:[/?#]\S*)?$", re.IGNORECASE)


@dataclass(frozen=True)
class UrlPayload:
    url: str


def detect_url(text: str) -> str | None:
    text = text.strip()
    if not text or any(c.isspace() for c in text):
        return None
    lower = text.lower()
    if lower.startswith(("http://", "https://")):
        parts = urlsplit(text)
        return text if parts.netloc else None
    if lower.startswith("localhost") and re.fullmatch(r"localhost(:\d{1,5})?(/\S*)?", lower):
        return "http://" + text
    m = _DOMAIN.match(text)
    if m and m.group(1).lower() in _KNOWN_TLDS:
        return "https://" + text
    return None


def search_url(terms: str, engine: str = DEFAULT_ENGINE) -> str:
    _name, template = SEARCH_ENGINES.get(engine, SEARCH_ENGINES[DEFAULT_ENGINE])
    return template.format(quote_plus(terms))


class LinksProvider:
    id = ID
    slow = False

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings

    async def search(self, query: Query) -> list[SearchResult]:
        results = []
        url = detect_url(query.text) if query.scope is None else None
        if url:
            results.append(SearchResult(
                id=f"url:{url}", provider=ID, category="Links",
                title=url, subtitle="Abrir no navegador", icon="web-browser-symbolic",
                score=0.97,
                actions=(Action("open", "Abrir no navegador"),
                         Action("copy", "Copiar link", copy_text=url)),
                payload=UrlPayload(url),
            ))
        if query.allows("web") and len(query.text) >= 2 and not url:
            engine = self._settings.search_engine if self._settings else DEFAULT_ENGINE
            if engine not in SEARCH_ENGINES:
                engine = DEFAULT_ENGINE
            target = search_url(query.text, engine)
            explicit = query.scope == "web"
            results.append(SearchResult(
                id="web:search", provider=ID, category="Web",
                title=f"Pesquisar “{query.text}” na web",
                subtitle=SEARCH_ENGINES[engine][0], icon="system-search-symbolic",
                score=1.0 if explicit else 0.01,
                actions=(Action("open", "Pesquisar"),
                         Action("copy", "Copiar link da pesquisa", copy_text=target)),
                payload=UrlPayload(target),
                pinned_last=not explicit,
            ))
        return results

    async def activate(self, result: SearchResult, action: Action, context: object) -> None:
        payload: UrlPayload = result.payload
        if action.id != "open":
            raise ValueError(f"ação desconhecida: {action.id}")
        await Gio.AppInfo.launch_default_for_uri_async(payload.url, context)
