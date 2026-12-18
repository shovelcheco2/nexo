from nexo.core.query import parse
from nexo.providers.documents import parse_output, score_rows


def test_parse_output_keeps_commas_in_snippet_and_dedupes():
    text = ("Results:\n"
            "  file:///home/u/a.pdf, …dose de 500 mg, duas vezes ao dia…, 2026-12-17T11:46:20Z\n"
            "  file:///home/u/a.pdf, …dose de 500 mg, duas vezes ao dia…, 2026-12-17T11:46:20Z\n"
            "  file:///home/u/b.txt, sem data, (null)\n")
    assert parse_output(text) == [
        ("file:///home/u/a.pdf", "…dose de 500 mg, duas vezes ao dia…", "2026-12-17T11:46:20Z"),
        ("file:///home/u/b.txt", "sem data", None),
    ]


def test_scores_follow_index_rank_and_skip_dependency_folders():
    rows = [
        ("file:///home/u/a.pdf", "x", None),
        ("file:///home/u/proj/node_modules/b.md", "x", None),
        ("file:///home/u/c.pdf", "x", None),
    ]
    scored = score_rows(parse("valproato"), rows, 0)
    assert [uri for _, uri, _ in scored] == ["file:///home/u/a.pdf", "file:///home/u/c.pdf"]
    assert scored[0][0] > scored[1][0]
    assert len(score_rows(parse("file: valproato"), rows, 0)) == 3
