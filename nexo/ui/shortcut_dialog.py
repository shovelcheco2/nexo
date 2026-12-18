from collections.abc import Callable

from gi.repository import Adw, Gdk, Gtk

MODIFIER_KEYS = {
    Gdk.KEY_Shift_L, Gdk.KEY_Shift_R, Gdk.KEY_Control_L, Gdk.KEY_Control_R,
    Gdk.KEY_Alt_L, Gdk.KEY_Alt_R, Gdk.KEY_Super_L, Gdk.KEY_Super_R,
    Gdk.KEY_Meta_L, Gdk.KEY_Meta_R, Gdk.KEY_ISO_Level3_Shift, Gdk.KEY_Caps_Lock,
}
FUNCTION_KEYS = {getattr(Gdk, f"KEY_F{n}") for n in range(1, 13)}


def accel_label(accel: str | None) -> str:
    if not accel:
        return "Nenhum"
    ok, key, mods = Gtk.accelerator_parse(accel)
    return Gtk.accelerator_get_label(key, mods) if ok else accel


class ShortcutDialog(Adw.AlertDialog):
    def __init__(self, on_chosen: Callable[[str], None]) -> None:
        super().__init__(heading="Novo atalho",
                         body="Pressione a combinação de teclas.\nEsc cancela.")
        self.add_response("cancel", "Cancelar")
        self.set_close_response("cancel")
        self._on_chosen = on_chosen
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)

    def _on_key(self, _ctrl, keyval: int, _keycode: int, state: Gdk.ModifierType) -> bool:
        mods = state & Gtk.accelerator_get_default_mod_mask()
        keyval = Gdk.keyval_to_lower(keyval)
        if keyval in MODIFIER_KEYS:
            return True
        if keyval == Gdk.KEY_Escape and not mods:
            self.close()
            return True
        if not mods and keyval not in FUNCTION_KEYS:
            self.set_body("Use pelo menos uma tecla modificadora (Ctrl, Alt ou Super).\nEsc cancela.")
            return True
        accel = Gtk.accelerator_name(keyval, mods)
        self.close()
        self._on_chosen(accel)
        return True
