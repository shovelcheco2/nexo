import pytest

from nexo.core.calc import CalcError, evaluate, looks_like_math


@pytest.mark.parametrize("expr, plain", [
    ("2+3*4", "14"),
    ("(2+3)*4", "20"),
    ("-2^2", "-4"),
    ("2^3^2", "512"),
    ("2^-1", "0,5"),
    ("200*10%", "20"),
    ("1.234,5+1", "1235,5"),
    ("1,5*2", "3"),
    ("0.1+0.2", "0,3"),
    ("1.250*12%", "150"),
    ("1.000.000/4", "250000"),
    ("0.125*8", "1"),
    ("2.5*2", "5"),
    ("3x4", "12"),
    ("sqrt 16", "4"),
    ("√(9)+1", "4"),
    ("-(-3)", "3"),
    ("10/3", "3,33333333333"),
])
def test_evaluate(expr, plain):
    assert evaluate(expr).plain == plain


def test_display_uses_brazilian_grouping_and_copy_formats():
    c = evaluate("13400/12")
    assert c.display == "1.116,66666667"
    assert c.plain == "1116,66666667"
    assert c.dotted == "1116.66666667"


def test_huge_and_tiny_numbers():
    assert evaluate("100000000*100000000000").display == "1 × 10¹⁹"
    assert evaluate("100000000*100000000000").plain == "1e19"


@pytest.mark.parametrize("expr", ["1/0", "2^99999", "7-", "(1+2", "abc", "__import__('os')",
                                  "(" * 500 + "1" + ")" * 500])
def test_errors_are_rejected_safely(expr):
    with pytest.raises(CalcError):
        evaluate(expr)


@pytest.mark.parametrize("text, expected", [
    ("13400/12", True), ("2pi", True), ("3x4", True), ("sqrt 16", True),
    ("2026", False), ("firefox", False), ("mp3 player", False), ("", False),
])
def test_looks_like_math(text, expected):
    assert looks_like_math(text) is expected
