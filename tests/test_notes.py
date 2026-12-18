import os

import pytest

from nexo.core.query import parse
from nexo.providers.notes import create_note, note_stem


def test_scope_prefix():
    q = parse("nota: comprar pão")
    assert q.scope == "notes" and q.text == "comprar pão"


@pytest.mark.parametrize("title, stem", [
    ("comprar pão", "comprar pão"),
    ("a/b: c?", "a b  c"),
    ("fim com ponto...", "fim com ponto"),
    ("   ", "Sem título"),
    ("x" * 100, "x" * 80),
])
def test_stem_follows_noteplain_rules(title, stem):
    assert note_stem(title) == stem


def test_create_never_overwrites(tmp_path):
    first = create_note(str(tmp_path), "ideia")
    second = create_note(str(tmp_path), "ideia")
    assert os.path.basename(first) == "ideia.txt"
    assert os.path.basename(second) == "ideia (2).txt"
    assert open(first, encoding="utf-8").read() == "ideia"
