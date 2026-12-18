import asyncio
import dataclasses
import time

from gi.repository import Gio

from nexo.core.query import Query
from nexo.core.result import SearchResult
from nexo.providers.files import FilesProvider, build_result, fts_expression, is_noisy, recency_bonus
from nexo.providers.notes import CATEGORY as NOTES_CATEGORY, is_note

ID = "documents"
CATEGORY = "Documentos"
LIMIT = 5
CANDIDATES = 15
MIN_QUERY = 4
CONTENT_WEIGHT = 0.45

# Os trechos são caros: primeiro escolhe os melhores documentos, depois gera só os deles.
SPARQL = (
    "SELECT ?url (REPLACE(fts:snippet(?d, \"\", \"\", \"…\", 14), \"\\\\s+\", \" \") AS ?snippet) ?modified "
    "WHERE { { SELECT ?d WHERE { GRAPH tracker:Documents { ?d a nfo:Document ; fts:match ~term } } "
    "ORDER BY DESC(fts:rank(?d)) LIMIT " + str(CANDIDATES) + " } "
    "GRAPH tracker:Documents { ?d fts:match ~term ; nie:isStoredAs ?f } "
    "?f nie:url ?url . OPTIONAL { ?f nfo:fileLastModified ?modified } } "
    "ORDER BY DESC(fts:rank(?d))"
)


def parse_output(text: str) -> list[tuple[str, str, str | None]]:
    # Colunas: url, trecho, data. A URL não tem ", " e a data também não;
    # o trecho pode ter, então fica com o que sobra no meio.
    rows = []
    seen = set()
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("file://"):
            continue
        uri, _, rest = line.partition(", ")
        snippet, _, modified = rest.rpartition(", ")
        if uri in seen:
            continue
        seen.add(uri)
        rows.append((uri, snippet.strip(), modified if modified and modified != "(null)" else None))
    return rows


def score_rows(query: Query, rows, now: float) -> list[tuple[float, str, str]]:
    scored = []
    for rank, (uri, snippet, modified) in enumerate(rows):
        path = Gio.File.new_for_uri(uri).get_path()
        if not path or (is_noisy(path) and query.scope != "files"):
            continue
        score = CONTENT_WEIGHT - rank * 0.005 + recency_bonus(modified, now)
        scored.append((score, uri, snippet))
    return scored


class DocumentsProvider(FilesProvider):
    id = ID

    async def search(self, query: Query) -> list[SearchResult]:
        if not self._program or not query.allows("files"):
            return []
        if len(query.folded) < MIN_QUERY:
            return []
        expression = fts_expression(query.tokens)
        if expression is None:
            return []
        output = await self._run_query(expression, SPARQL)
        scored = score_rows(query, parse_output(output), time.time())[:LIMIT]
        infos = await asyncio.gather(*(self._query_info(uri) for _, uri, _ in scored))
        send = await self._can_send()
        return [
            dataclasses.replace(build_result(uri, info, score, send=send), provider=ID,
                                category=NOTES_CATEGORY if is_note(Gio.File.new_for_uri(uri).get_path()) else CATEGORY,
                                subtitle=snippet or info.get_display_name(), kind="excerpt")
            for (score, uri, snippet), info in zip(scored, infos)
            if info is not None
        ]

    async def resolve(self, result_id: str) -> SearchResult | None:
        result = await super().resolve(result_id)
        return dataclasses.replace(result, provider=ID) if result else None
