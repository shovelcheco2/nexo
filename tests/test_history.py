from nexo.core.history import MAX_BONUS, History

DAY = 86400.0


def test_record_recent_and_bonus(tmp_path):
    h = History(str(tmp_path / "h.db"))
    h.record("apps", "app:a", "fir", now=1000)
    h.record("apps", "app:b", "", now=2000)
    assert h.recent(5) == [("apps", "app:b"), ("apps", "app:a")]
    assert h.bonus("app:a", "fi", now=1000) > h.bonus("app:b", "fi", now=2000) > 0
    assert h.bonus("app:c", "fi", now=2000) == 0


def test_bonus_is_capped_and_decays(tmp_path):
    h = History(str(tmp_path / "h.db"))
    for _ in range(50):
        h.record("apps", "app:a", "x", now=0)
    h.set_favorite("apps", "app:a", True)
    assert h.bonus("app:a", "x", now=0) == MAX_BONUS
    assert h.bonus("app:a", "x", now=120 * DAY) < MAX_BONUS / 2


def test_persists_and_clear_keeps_favorites(tmp_path):
    path = str(tmp_path / "h.db")
    h = History(path)
    h.record("apps", "app:a", "q", now=1)
    h.set_favorite("files", "file:///x", True)
    h2 = History(path)
    assert h2.recent(5) == [("apps", "app:a")]
    assert h2.favorites() == [("files", "file:///x")]
    h2.clear()
    assert History(path).recent(5) == []
    assert History(path).is_favorite("file:///x")


def test_forget(tmp_path):
    h = History(str(tmp_path / "h.db"))
    h.record("apps", "app:a", "q", now=1)
    h.forget("app:a")
    assert h.recent(5) == [] and h.bonus("app:a", "q", now=1) == 0
