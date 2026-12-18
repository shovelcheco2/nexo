import pytest

from nexo.core.ranking import best_match, match
from nexo.core.text import fold


def score(q, t):
    m = match(q, t)
    return m.score if m else 0.0


def test_relevance_order_golden():
    exact = score("firefox", "Firefox")
    prefix = score("fire", "Firefox")
    words = score("vis cod", "Visual Studio Code")
    substring = score("fox", "Firefox")
    subseq = score("ffx", "Firefox")
    assert exact > prefix > words > substring > subseq > 0


def test_accents_and_case_are_ignored():
    assert score("relatorio", "Relatório Final") >= 0.9
    assert score(fold("ORÇAMENTO"), "orçamento 2026.ods") >= 0.9


def test_punctuation_is_ignored():
    assert score("wifi", "Wi-Fi") >= 0.85
    assert score("vscode", "VS Code") >= 0.85


def test_initials():
    assert score("vsc", "Visual Studio Code") > score("vsc", "Vasco")


def test_typo_tolerance_only_for_longer_queries():
    assert score("firfox", "Firefox") > 0
    assert score("fx", "Gimp") == 0


def test_no_match():
    assert match("zzz", "Firefox") is None


def test_highlight_positions_point_at_original_text():
    m = match("rel", "Relatório")
    assert m.positions == (0, 1, 2)
    m = match("orc", "Ação orçamento")
    assert "".join("Ação orçamento"[i] for i in m.positions).lower() == "orç"


def test_secondary_fields_weigh_less():
    primary = best_match("web", "Web Browser", ("navegador",))
    secondary = best_match("navegador", "Firefox", ("Navegador web",))
    assert primary.score > secondary.score
    assert secondary.positions == ()


@pytest.mark.parametrize("q", ["", " "])
def test_empty_query(q):
    assert match(q.strip(), "Firefox") is None or match(q.strip(), "Firefox").score == 0


def test_weak_secondary_matches_are_ignored():
    assert best_match("brave", "Verso", ("Letras do Spotify",)) is None
