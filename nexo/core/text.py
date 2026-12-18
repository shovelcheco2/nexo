import unicodedata


def _fold_char(char: str) -> str:
    decomposed = unicodedata.normalize("NFKD", char)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).casefold()


def fold(text: str) -> str:
    return "".join(_fold_char(c) for c in text)


def fold_with_map(text: str) -> tuple[str, list[int]]:
    """Retorna o texto normalizado e, para cada caractere dele, o índice no original."""
    out: list[str] = []
    index_map: list[int] = []
    for i, char in enumerate(text):
        folded = _fold_char(char)
        out.append(folded)
        index_map.extend([i] * len(folded))
    return "".join(out), index_map


def word_starts(text: str) -> list[int]:
    starts = []
    prev = ""
    for i, char in enumerate(text):
        if char.isalnum() and (
            not prev.isalnum()
            or (prev.islower() and char.isupper())
            or (prev.isalpha() != char.isalpha())
        ):
            starts.append(i)
        prev = char
    return starts
