from nexo.core.settings import Settings


def test_keep_query_defaults_on_and_persists(tmp_path):
    path = str(tmp_path / "nexo.conf")
    settings = Settings(path)
    assert settings.keep_query is True
    settings.keep_query = False
    settings.save()
    assert Settings(path).keep_query is False
