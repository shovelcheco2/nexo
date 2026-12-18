import pytest

from nexo.providers.links import detect_url, search_url


@pytest.mark.parametrize("text, url", [
    ("github.com", "https://github.com"),
    ("https://gnome.org/x?y=1", "https://gnome.org/x?y=1"),
    ("http://localhost:8000", "http://localhost:8000"),
    ("localhost:5173/app", "http://localhost:5173/app"),
    ("gov.br", "https://gov.br"),
])
def test_detect_url(text, url):
    assert detect_url(text) == url


@pytest.mark.parametrize("text", ["firefox", "relatorio.pdf", "a b.com", "13400/12",
                                  "javascript:alert(1)", "file:///etc/passwd", "https://"])
def test_not_urls(text):
    assert detect_url(text) is None


def test_search_url_is_encoded():
    url = search_url("café & pão")
    assert " " not in url
    assert "caf%C3%A9" in url and "%26" in url
