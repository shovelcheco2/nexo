from dataclasses import dataclass

from nexo.core.text import fold_with_map, word_starts

EXACT = 1.0
PREFIX = 0.90
WORD_PREFIXES = 0.80
INITIALS = 0.74
SUBSTRING = 0.62
SUBSEQUENCE = 0.30
TYPO = 0.45
SECONDARY_FIELD_WEIGHT = 0.85


@dataclass(frozen=True)
class Match:
    score: float
    positions: tuple[int, ...] = ()


def match(query: str, text: str) -> Match | None:
    if not query or not text:
        return None
    folded, index_map = fold_with_map(text)
    starts_orig = word_starts(text)
    orig_to_folded: dict[int, int] = {}
    for folded_i, orig_i in enumerate(index_map):
        orig_to_folded.setdefault(orig_i, folded_i)
    starts = [orig_to_folded[i] for i in starts_orig if i in orig_to_folded]

    def to_orig(indices) -> tuple[int, ...]:
        return tuple(sorted({index_map[i] for i in indices}))

    coverage = len(query) / max(len(folded), 1)

    if folded == query:
        return Match(EXACT, to_orig(range(len(folded))))

    if folded.startswith(query):
        return Match(PREFIX + 0.08 * coverage, to_orig(range(len(query))))

    # "wifi" -> "Wi-Fi", "vscode" -> "VS Code"
    alnum_idx = [i for i, c in enumerate(folded) if c.isalnum()]
    alnum = "".join(folded[i] for i in alnum_idx)
    compact_q = "".join(c for c in query if c.isalnum())
    if compact_q and len(alnum) != len(folded) and alnum.startswith(compact_q):
        return Match(PREFIX - 0.02 + 0.08 * coverage, to_orig(alnum_idx[: len(compact_q)]))

    tokens = query.split()
    word_hit = _match_word_prefixes(tokens, folded, starts)
    if word_hit is not None:
        first_word_bonus = 0.03 if word_hit and word_hit[0] == (starts[0] if starts else 0) else 0.0
        return Match(WORD_PREFIXES + 0.06 * coverage + first_word_bonus, to_orig(word_hit))

    compact = query.replace(" ", "")
    if len(compact) >= 2 and len(starts) >= 2:
        initials = "".join(folded[s] for s in starts)
        if initials.startswith(compact):
            return Match(INITIALS + 0.04 * len(compact) / len(initials),
                         to_orig(starts[: len(compact)]))

    pos = folded.find(query)
    if pos >= 0:
        early = 0.04 * (1 - pos / max(len(folded), 1))
        return Match(SUBSTRING + 0.04 * coverage + early, to_orig(range(pos, pos + len(query))))

    if len(compact) >= 3:
        seq = _subsequence(compact, folded)
        if seq is not None:
            span = seq[-1] - seq[0] + 1
            tightness = len(compact) / span
            if span <= len(compact) * 3:
                return Match(SUBSEQUENCE + 0.2 * tightness, to_orig(seq))

    if len(tokens) == 1 and len(compact) >= 4:
        for start in starts:
            word = _word_at(folded, start)
            if _close_to_prefix(compact, word):
                return Match(TYPO, ())
    return None


def best_match(query: str, primary: str, secondary: tuple[str, ...] = ()) -> Match | None:
    best = match(query, primary)
    for field in secondary:
        m = match(query, field)
        if m is not None and m.score >= SUBSTRING:
            weighted = Match(m.score * SECONDARY_FIELD_WEIGHT)
            if best is None or weighted.score > best.score:
                best = weighted
    return best


def _match_word_prefixes(tokens, folded: str, starts: list[int]) -> list[int] | None:
    used: set[int] = set()
    positions: list[int] = []
    for token in tokens:
        for s in starts:
            if s not in used and folded.startswith(token, s):
                used.add(s)
                positions.extend(range(s, s + len(token)))
                break
        else:
            return None
    return positions


def _subsequence(needle: str, hay: str) -> list[int] | None:
    positions = []
    i = 0
    for char in needle:
        i = hay.find(char, i)
        if i < 0:
            return None
        positions.append(i)
        i += 1
    return positions


def _word_at(folded: str, start: int) -> str:
    end = start
    while end < len(folded) and folded[end].isalnum():
        end += 1
    return folded[start:end]


def _close_to_prefix(query: str, word: str) -> bool:
    n = len(query)
    return any(_osa_distance(query, word[:k]) <= 1 for k in (n - 1, n, n + 1) if 0 < k <= len(word))


def _osa_distance(a: str, b: str) -> int:
    """Distância de Damerau-Levenshtein restrita (optimal string alignment)."""
    prev2: list[int] = []
    prev = list(range(len(b) + 1))
    for i in range(1, len(a) + 1):
        cur = [i] + [0] * len(b)
        for j in range(1, len(b) + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost)
            if i > 1 and j > 1 and a[i - 1] == b[j - 2] and a[i - 2] == b[j - 1]:
                cur[j] = min(cur[j], prev2[j - 2] + 1)
        prev2, prev = prev, cur
    return prev[-1]
