from nexo.core.query import parse
from nexo.providers.files import fts_expression, parse_output, score_candidates


def test_fts_expression_strips_syntax():
    assert fts_expression(("relat.", "2026")) == "relat* 2026*"
    assert fts_expression(('x"', "}", "OR")) == "x* OR*"
    assert fts_expression(("--",)) is None


def test_parse_output():
    text = ("Results:\n"
            "  file:///home/u/Relat%C3%B3rio%2C%20final.pdf, 2026-12-17T11:46:20Z\n"
            "  file:///home/u/pasta, (null)\n")
    assert parse_output(text) == [
        ("file:///home/u/Relat%C3%B3rio%2C%20final.pdf", "2026-12-17T11:46:20Z"),
        ("file:///home/u/pasta", None),
    ]


def test_name_match_beats_path_only_and_recency_breaks_ties():
    now = 1_800_000_000.0
    rows = [
        ("file:///home/u/old/relatorio.pdf", "2020-01-01T00:00:00Z"),
        ("file:///home/u/new/relatorio.pdf", "2026-12-17T00:00:00Z"),
        ("file:///home/u/relatorio-antigo/x.txt", "2026-12-17T00:00:00Z"),
    ]
    scored = score_candidates(parse("relatorio"), rows, now)
    names = [(s[2], s[0]) for s in scored]
    assert names[0][0] == "relatorio.pdf" and "/new/" in scored[0][1]
    assert all(n != "x.txt" for n, _ in names[:2])


def test_dependency_folders_only_with_file_scope():
    rows = [("file:///home/u/proj/node_modules/relatorio.js", None)]
    assert score_candidates(parse("relatorio"), rows, 0) == []
    assert len(score_candidates(parse("file: relatorio"), rows, 0)) == 1
