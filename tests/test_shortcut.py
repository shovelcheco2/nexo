import pytest
from gi.repository import Gio

from nexo.core import shortcut

pytestmark = pytest.mark.skipif(not shortcut.available(), reason="sem esquemas de teclado do GNOME")


@pytest.fixture(autouse=True)
def clean_bindings():
    media = Gio.Settings.new(shortcut.MEDIA_KEYS)
    media.reset("custom-keybindings")
    Gio.Settings.new("org.gnome.desktop.wm.keybindings").reset("activate-window-menu")
    yield
    media.reset("custom-keybindings")


def add_custom(path, name, command, binding):
    media = Gio.Settings.new(shortcut.MEDIA_KEYS)
    media.set_strv("custom-keybindings", list(media.get_strv("custom-keybindings")) + [path])
    custom = Gio.Settings.new_with_path(shortcut.CUSTOM, path)
    custom.set_string("name", name)
    custom.set_string("command", command)
    custom.set_string("binding", binding)


def test_creates_and_updates_own_binding():
    assert shortcut.current() is None
    shortcut.set_binding("<Super>k")
    assert shortcut.current() == "<Super>k"
    assert shortcut.own_path() == shortcut.OWN_PATH
    shortcut.set_binding("<Control><Alt>n")
    assert shortcut.current() == "<Control><Alt>n"
    assert Gio.Settings.new(shortcut.MEDIA_KEYS).get_strv("custom-keybindings") == [shortcut.OWN_PATH]


def test_reuses_binding_created_by_hand():
    path = shortcut.CUSTOM_BASE + "custom0/"
    add_custom(path, "Launcher", "/home/u/.local/bin/nexo-toggle", "<Super>j")
    assert shortcut.own_path() == path and shortcut.current() == "<Super>j"
    shortcut.set_binding("<Super>m")
    assert Gio.Settings.new(shortcut.MEDIA_KEYS).get_strv("custom-keybindings") == [path]


def test_conflicts_and_release():
    add_custom(shortcut.CUSTOM_BASE + "custom0/", "Print", "flameshot gui", "<Shift><Super>s")
    found = shortcut.conflicts("<Super><Shift>s")
    assert [c.description for c in found] == ["Print"]
    shortcut.release(found[0])
    assert shortcut.conflicts("<Shift><Super>s") == []

    window_menu = shortcut.conflicts("<Alt>space")
    assert any(c.key == "activate-window-menu" for c in window_menu)
    for c in window_menu:
        shortcut.release(c)
    assert shortcut.conflicts("<Alt>space") == []


def test_own_binding_is_not_a_conflict():
    shortcut.set_binding("<Super>k")
    assert shortcut.conflicts("<Super>k") == []
