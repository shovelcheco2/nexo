from nexo.core.query import parse, with_scope


def test_plain_query_is_folded_and_tokenized():
    q = parse("  Relatório   Final ")
    assert q.text == "Relatório   Final"
    assert q.folded == "relatorio final"
    assert q.tokens == ("relatorio", "final")
    assert q.scope is None and q.allows("files") and q.allows("apps")


def test_scope_prefixes():
    assert parse("file: orçamento").scope == "files"
    assert parse("file: orçamento").text == "orçamento"
    assert parse("Arquivo:nota").scope == "files"
    assert parse("web: gnome 50").scope == "web"
    assert parse("=2+2").scope == "calc" and parse("=2+2").text == "2+2"
    assert not parse("app: x").allows("files")


def test_colon_in_normal_text_is_not_a_scope():
    assert parse("https://example.com").scope is None
    assert parse("nota: ideia").scope is None
    assert parse("10:30").scope is None


def test_with_scope_round_trips():
    assert parse(with_scope("files", "orçamento")).scope == "files"
    assert with_scope(None, "x") == "x"
