import os

import pytest

from nexo.core.query import parse
from nexo.core.settings import Settings
from nexo.providers.notes import NotePlain, create_note, note_stem, notes_dir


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


class FakeApp:
    def __init__(self, commandline):
        self.commandline = commandline

    def get_commandline(self):
        return self.commandline


@pytest.mark.parametrize("commandline, enabled, expected", [
    ("noteplain %f", True, True),
    ("noteplain %f", False, False),
    ("noteplain", True, False),
    (None, True, False),
])
def test_noteplain_handles_notes(monkeypatch, tmp_path, commandline, enabled, expected):
    settings = Settings(str(tmp_path / "nexo.conf"))
    settings.noteplain = enabled
    noteplain = NotePlain(settings)
    app = FakeApp(commandline) if commandline else None
    monkeypatch.setattr(NotePlain, "app", staticmethod(lambda: app))
    assert noteplain.handles(os.path.join(notes_dir(), "ideia.txt")) is expected
    assert noteplain.handles(os.path.join(str(tmp_path), "ideia.txt")) is False


def test_noteplain_setting_persists(tmp_path):
    path = str(tmp_path / "nexo.conf")
    settings = Settings(path)
    settings.noteplain = False
    settings.save()
    assert Settings(path).noteplain is False
