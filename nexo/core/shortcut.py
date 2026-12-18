import os
from dataclasses import dataclass

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gio, GLib, Gtk  # noqa: E402

MEDIA_KEYS = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM = MEDIA_KEYS + ".custom-keybinding"
CUSTOM_BASE = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/"
OWN_PATH = CUSTOM_BASE + "nexo/"
COMMAND = "nexo-toggle"

KEYBINDING_SCHEMAS = (
    ("org.gnome.desktop.wm.keybindings", "Janelas"),
    ("org.gnome.shell.keybindings", "GNOME Shell"),
    ("org.gnome.mutter.keybindings", "Janelas"),
    ("org.gnome.mutter.wayland.keybindings", "Janelas"),
    (MEDIA_KEYS, "Sistema"),
)


@dataclass(frozen=True)
class Conflict:
    schema: str
    key: str
    description: str
    custom_path: str | None = None


def _schema_exists(schema_id: str) -> bool:
    source = Gio.SettingsSchemaSource.get_default()
    return source is not None and source.lookup(schema_id, True) is not None


def available() -> bool:
    return _schema_exists(MEDIA_KEYS)


def command_path() -> str:
    return GLib.find_program_in_path(COMMAND) or os.path.expanduser(f"~/.local/bin/{COMMAND}")


def _custom_paths() -> list[str]:
    return list(Gio.Settings.new(MEDIA_KEYS).get_strv("custom-keybindings"))


def _custom(path: str) -> Gio.Settings:
    return Gio.Settings.new_with_path(CUSTOM, path)


def own_path() -> str | None:
    """Atalho personalizado que já chama o nexo-toggle, mesmo criado à mão."""
    for path in _custom_paths():
        if os.path.basename(_custom(path).get_string("command").split(" ")[0]) == COMMAND:
            return path
    return None


def current() -> str | None:
    path = own_path()
    accel = _custom(path).get_string("binding") if path else ""
    return accel or None


def _normalize(accel: str) -> str | None:
    ok, key, mods = Gtk.accelerator_parse(accel)
    return f"{int(key)}:{int(mods)}" if ok and key else None


def conflicts(accel: str) -> list[Conflict]:
    target = _normalize(accel)
    if target is None:
        return []
    found = []
    mine = own_path()
    for path in _custom_paths():
        if path == mine:
            continue
        settings = _custom(path)
        if _normalize(settings.get_string("binding")) == target:
            found.append(Conflict(CUSTOM, "binding", settings.get_string("name") or "Atalho personalizado", path))
    for schema_id, area in KEYBINDING_SCHEMAS:
        if not _schema_exists(schema_id):
            continue
        settings = Gio.Settings.new(schema_id)
        schema = settings.props.settings_schema
        for key in schema.list_keys():
            value = settings.get_value(key)
            if value.get_type_string() == "as":
                bindings = value.unpack()
            elif value.get_type_string() == "s":
                bindings = [value.unpack()]
            else:
                continue
            if any(_normalize(b) == target for b in bindings if b):
                summary = schema.get_key(key).get_summary() or key
                found.append(Conflict(schema_id, key, f"{area}: {summary}"))
    return found


def release(conflict: Conflict) -> None:
    if conflict.custom_path:
        _custom(conflict.custom_path).set_string("binding", "")
        return
    settings = Gio.Settings.new(conflict.schema)
    if settings.get_value(conflict.key).get_type_string() == "as":
        settings.set_strv(conflict.key, [])
    else:
        settings.set_string(conflict.key, "")


def set_binding(accel: str | None) -> None:
    path = own_path()
    if path is None:
        if not accel:
            return
        path = OWN_PATH
        media = Gio.Settings.new(MEDIA_KEYS)
        media.set_strv("custom-keybindings", _custom_paths() + [path])
    settings = _custom(path)
    settings.set_string("name", "Nexo")
    settings.set_string("command", command_path())
    settings.set_string("binding", accel or "")
