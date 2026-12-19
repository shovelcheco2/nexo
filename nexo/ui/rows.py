from gi.repository import Gio, GLib, Gtk, Pango

from nexo.core.result import Action, SearchResult

ICON_SIZE = 22
TOP_HIT_ICON_SIZE = 30
FALLBACK_ICON = "application-x-executable"


def highlight_markup(text: str, positions: tuple[int, ...]) -> str:
    if not positions:
        return GLib.markup_escape_text(text)
    marked = set(positions)
    parts: list[str] = []
    run: list[str] = []
    run_bold = False
    for i, char in enumerate(text):
        bold = i in marked
        if bold != run_bold and run:
            parts.append(_wrap("".join(run), run_bold))
            run = []
        run_bold = bold
        run.append(char)
    if run:
        parts.append(_wrap("".join(run), run_bold))
    return "".join(parts)


def _wrap(text: str, bold: bool) -> str:
    escaped = GLib.markup_escape_text(text)
    return f"<b>{escaped}</b>" if bold else escaped


def icon_from_string(icon: str | None) -> Gio.Icon:
    if icon:
        try:
            return Gio.Icon.new_for_string(icon)
        except GLib.Error:
            pass
    return Gio.ThemedIcon.new(FALLBACK_ICON)


class ResultRow(Gtk.ListBoxRow):
    factor = 1.0

    def __init__(self, result: SearchResult, section: str, top_hit: bool) -> None:
        super().__init__()
        self.result = result
        self.section = section
        self.set_activatable(True)

        box = Gtk.Box(spacing=12, valign=Gtk.Align.CENTER)
        box.add_css_class("result")
        if top_hit:
            box.add_css_class("top-hit")
        is_calc = result.kind == "calculation"
        if is_calc:
            box.add_css_class("calculation")
            if not any(c.isdigit() for c in result.title[:1]):
                box.add_css_class("long")

        image = Gtk.Image.new_from_gicon(icon_from_string(result.icon))
        image.set_pixel_size(round((TOP_HIT_ICON_SIZE if top_hit else ICON_SIZE) * self.factor))
        box.append(image)

        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True)
        title = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.END, use_markup=True)
        title.set_markup(highlight_markup(result.title, result.highlight))
        title.add_css_class("result-title")
        show_subtitle = bool(result.subtitle) and result.subtitle.casefold() != result.title.casefold()
        subtitle = Gtk.Label(label=result.subtitle, xalign=0, visible=show_subtitle,
                             ellipsize=Pango.EllipsizeMode.MIDDLE if result.subtitle.startswith(("~", "/"))
                             else Pango.EllipsizeMode.END)
        subtitle.add_css_class("result-subtitle")
        if is_calc:
            texts.append(subtitle)
            texts.append(title)
            title.set_selectable(False)
        elif top_hit or result.kind == "excerpt":
            texts.append(title)
            texts.append(subtitle)
        else:
            texts.set_orientation(Gtk.Orientation.HORIZONTAL)
            texts.set_spacing(8)
            title.set_hexpand(False)
            texts.append(title)
            subtitle.set_hexpand(True)
            texts.append(subtitle)
        box.append(texts)

        hint = Gtk.Label(label=f"{result.primary_action.label}  ↵")
        hint.add_css_class("result-hint")
        box.append(hint)
        self.set_child(box)

        self.update_property([Gtk.AccessibleProperty.LABEL],
                             [f"{result.title}, {result.subtitle}" if result.subtitle else result.title])


class ActionRow(Gtk.ListBoxRow):
    def __init__(self, action: Action) -> None:
        super().__init__()
        self.action = action
        box = Gtk.Box(spacing=12)
        box.add_css_class("result")
        label = Gtk.Label(label=action.label, xalign=0, hexpand=True)
        label.add_css_class("result-title")
        box.append(label)
        if action.shortcut:
            shortcut = Gtk.Label(label=action.shortcut)
            shortcut.add_css_class("action-shortcut")
            box.append(shortcut)
        self.set_child(box)


def section_header(title: str) -> Gtk.Widget:
    label = Gtk.Label(label=title, xalign=0, accessible_role=Gtk.AccessibleRole.HEADING)
    label.add_css_class("section-header")
    return label
