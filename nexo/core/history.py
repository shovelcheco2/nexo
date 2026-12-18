import math
import os
import sqlite3
import time
from dataclasses import dataclass

from gi.repository import GLib

HALF_LIFE_S = 14 * 86400
MAX_ENTRIES = 500
FREQUENCY_BONUS = 0.06
QUERY_BONUS = 0.12
FAVORITE_BONUS = 0.05
MAX_BONUS = 0.15

SCHEMA = """
CREATE TABLE IF NOT EXISTS uses (
    result_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    count INTEGER NOT NULL,
    last REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS queries (
    query TEXT NOT NULL,
    result_id TEXT NOT NULL,
    count INTEGER NOT NULL,
    last REAL NOT NULL,
    PRIMARY KEY (query, result_id)
);
CREATE TABLE IF NOT EXISTS favorites (
    result_id TEXT PRIMARY KEY,
    provider TEXT NOT NULL,
    added REAL NOT NULL
);
"""


@dataclass
class Use:
    provider: str
    count: int
    last: float


def decay(last: float, now: float) -> float:
    return 0.5 ** (max(0.0, now - last) / HALF_LIFE_S)


class History:
    def __init__(self, path: str | None = None) -> None:
        if path is None:
            directory = os.path.join(GLib.get_user_state_dir(), "nexo")
            os.makedirs(directory, mode=0o700, exist_ok=True)
            path = os.path.join(directory, "historico.db")
        self._db = sqlite3.connect(path)
        self._db.executescript(SCHEMA)
        self._uses: dict[str, Use] = {
            rid: Use(provider, count, last)
            for rid, provider, count, last in self._db.execute("SELECT result_id, provider, count, last FROM uses")
        }
        self._queries: dict[str, dict[str, tuple[int, float]]] = {}
        for query, rid, count, last in self._db.execute("SELECT query, result_id, count, last FROM queries"):
            self._queries.setdefault(rid, {})[query] = (count, last)
        self._favorites: dict[str, tuple[str, float]] = {
            rid: (provider, added)
            for rid, provider, added in self._db.execute("SELECT result_id, provider, added FROM favorites")
        }

    def record(self, provider: str, result_id: str, query: str, now: float | None = None) -> None:
        now = time.time() if now is None else now
        use = self._uses.get(result_id)
        count = use.count + 1 if use else 1
        self._uses[result_id] = Use(provider, count, now)
        with self._db:
            self._db.execute(
                "INSERT INTO uses VALUES (?, ?, ?, ?) ON CONFLICT(result_id) "
                "DO UPDATE SET count = excluded.count, last = excluded.last",
                (result_id, provider, count, now))
            if query:
                previous = self._queries.setdefault(result_id, {}).get(query, (0, 0.0))
                self._queries[result_id][query] = (previous[0] + 1, now)
                self._db.execute(
                    "INSERT INTO queries VALUES (?, ?, ?, ?) ON CONFLICT(query, result_id) "
                    "DO UPDATE SET count = excluded.count, last = excluded.last",
                    (query, result_id, previous[0] + 1, now))
            if len(self._uses) > MAX_ENTRIES:
                self._prune()

    def _prune(self) -> None:
        keep = sorted(self._uses, key=lambda rid: self._uses[rid].last, reverse=True)[:MAX_ENTRIES]
        for rid in set(self._uses) - set(keep):
            del self._uses[rid]
            self._queries.pop(rid, None)
            self._db.execute("DELETE FROM uses WHERE result_id = ?", (rid,))
            self._db.execute("DELETE FROM queries WHERE result_id = ?", (rid,))

    def bonus(self, result_id: str, query: str, now: float | None = None) -> float:
        now = time.time() if now is None else now
        total = FAVORITE_BONUS if result_id in self._favorites else 0.0
        use = self._uses.get(result_id)
        if use is not None:
            total += FREQUENCY_BONUS * min(1.0, math.log2(1 + use.count) / 5) * decay(use.last, now)
        if query:
            strength = max(
                (min(1.0, count / 3) * decay(last, now)
                 for typed, (count, last) in self._queries.get(result_id, {}).items()
                 if typed.startswith(query)),
                default=0.0)
            total += QUERY_BONUS * strength
        return min(total, MAX_BONUS)

    def recent(self, limit: int) -> list[tuple[str, str]]:
        ordered = sorted(self._uses.items(), key=lambda item: item[1].last, reverse=True)
        return [(use.provider, rid) for rid, use in ordered[:limit]]

    def favorites(self) -> list[tuple[str, str]]:
        ordered = sorted(self._favorites.items(), key=lambda item: item[1][1])
        return [(provider, rid) for rid, (provider, _added) in ordered]

    def is_favorite(self, result_id: str) -> bool:
        return result_id in self._favorites

    def set_favorite(self, provider: str, result_id: str, favorite: bool) -> None:
        with self._db:
            if favorite:
                added = time.time()
                self._favorites[result_id] = (provider, added)
                self._db.execute("INSERT OR REPLACE INTO favorites VALUES (?, ?, ?)", (result_id, provider, added))
            else:
                self._favorites.pop(result_id, None)
                self._db.execute("DELETE FROM favorites WHERE result_id = ?", (result_id,))

    def forget(self, result_id: str) -> None:
        self._uses.pop(result_id, None)
        self._queries.pop(result_id, None)
        with self._db:
            self._db.execute("DELETE FROM uses WHERE result_id = ?", (result_id,))
            self._db.execute("DELETE FROM queries WHERE result_id = ?", (result_id,))

    def clear(self) -> None:
        self._uses.clear()
        self._queries.clear()
        with self._db:
            self._db.execute("DELETE FROM uses")
            self._db.execute("DELETE FROM queries")
