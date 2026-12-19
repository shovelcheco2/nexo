import asyncio
import logging
from pathlib import Path

from gi.repository import Adw, Gdk, GLib, Gtk, Pango

from nexo.core.engine import RECENT_TITLE, Engine
from nexo.core.query import parse, with_scope
from nexo.core.result import TOP_HIT_TITLE, Action, SearchResult, group
from nexo.ui.rows import ActionRow, ResultRow, section_header
from nexo.ui.scale import monitor_factor, scaled_css

log = logging.getLogger(__name__)

WINDOW_WIDTH = 580
MAX_LIST_HEIGHT = 330
SEARCH_ICON_SIZE = 17
RECENTER_TIMEOUT_MS = 1000
PRESENT_WAIT_MS = 200
REVEAL_FALLBACK_MS = 1000
HIDDEN_OPACITY = 1 / 255
# Esconder e mostrar no mesmo ciclo derruba a conexão com o Wayland (erro de protocolo 71).
RECENTER_DELAY_MS = 50
STYLE = Path(__file__).with_name("style.css")
CLOSE_AFTER_COPY_MS = 450
SCOPE_LABELS = {"files": "Arquivos", "apps": "Aplicativos", "web": "Web", "calc": "Calculadora",
                "notes": "Nova nota"}


FAVORITE_ACTION = "nexo:favorite"
FORGET_ACTION = "nexo:forget"


class LauncherWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, engine_factory) -> None:
        super().__init__(application=app, title="Nexo", resizable=False,
                         default_width=WINDOW_WIDTH, hide_on_close=True)
        self.add_css_class("launcher")
        # Adw.ApplicationWindow tem mínimo de 360×200; recolhida, a janela é só a barra.
        self.set_size_request(WINDOW_WIDTH, -1)
        self._factor = None
        self._style = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), self._style, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        # No Wayland a janela só sabe em que monitor está depois de aparecer, pelo enter-monitor.
        self.connect("realize", lambda *_: self.get_surface().connect("enter-monitor", self._on_enter_monitor))
        self.engine: Engine = engine_factory(self._on_results)
        self._results: list[SearchResult] = []
        self._final = True
        self._status_source = 0
        self._close_source = 0
        self._was_active = False
        self._busy_activating = False
        self._recentering = False
        self._present_source = 0
        self._reveal_source = 0
        self._scope: str | None = None
        self._shown_generation = -1
        self._user_moved = False
        self._setting_text = False

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.set_content(root)

        search_row = Gtk.Box(spacing=10)
        search_row.add_css_class("search-row")
        icon = Gtk.Image.new_from_icon_name("system-search-symbolic")
        icon.set_pixel_size(SEARCH_ICON_SIZE)
        self.search_icon = icon
        icon.add_css_class("search-icon")
        search_row.append(icon)
        self.scope_chip = Gtk.Label(visible=False, valign=Gtk.Align.CENTER)
        self.scope_chip.add_css_class("scope-chip")
        search_row.append(self.scope_chip)
        self.entry = Gtk.Text(hexpand=True, valign=Gtk.Align.CENTER,
                              placeholder_text="Buscar")
        self.entry.add_css_class("search-text")
        self.entry.update_property([Gtk.AccessibleProperty.LABEL], ["Buscar"])
        self.entry.connect("changed", self._on_text_changed)
        self.entry.connect("activate", lambda *_: self._activate_selected())
        search_row.append(self.entry)
        self.settings_button = Gtk.Button(icon_name="emblem-system-symbolic", valign=Gtk.Align.CENTER,
                                          focusable=False, tooltip_text="Preferências (Ctrl+,)")
        self.settings_button.add_css_class("flat")
        self.settings_button.add_css_class("settings-button")
        self.settings_button.update_property([Gtk.AccessibleProperty.LABEL], ["Preferências"])
        self.settings_button.connect("clicked", lambda _b: self.get_application().show_preferences())
        search_row.append(self.settings_button)
        root.append(search_row)

        self.expanded = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, visible=False)
        divider = Gtk.Box()
        divider.add_css_class("divider")
        self.expanded.append(divider)

        self.results_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.results_list.add_css_class("results")
        self.results_list.set_header_func(self._header_func)
        self.results_list.connect("row-activated", lambda _l, row: self._activate(row.result))
        self.results_list.update_property([Gtk.AccessibleProperty.LABEL], ["Resultados"])

        self.actions_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.actions_list.add_css_class("actions")
        self.actions_list.connect("row-activated", lambda _l, row: self._run_action(row.action))

        self.empty_label = Gtk.Label(label="Nenhum resultado")
        self.empty_label.add_css_class("empty-state")

        self.stack = Gtk.Stack(vhomogeneous=False, hhomogeneous=True,
                               transition_type=Gtk.StackTransitionType.NONE)
        self.stack.add_named(self.results_list, "results")
        self.stack.add_named(self.actions_list, "actions")
        self.stack.add_named(self.empty_label, "empty")

        self.scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                                           propagate_natural_height=True,
                                           max_content_height=MAX_LIST_HEIGHT)
        self.scroller.set_child(self.stack)
        self.expanded.append(self.scroller)

        footer = Gtk.Box(spacing=8)
        footer.add_css_class("footer")
        self.footer_context = Gtk.Label(xalign=0, hexpand=True, ellipsize=Pango.EllipsizeMode.END)
        self.footer_context.add_css_class("footer-context")
        footer.append(self.footer_context)
        self.footer_hints = Gtk.Box(spacing=12)
        footer.append(self.footer_hints)
        self.expanded.append(footer)
        root.append(self.expanded)

        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key_pressed)
        self.add_controller(keys)
        self.connect("notify::is-active", self._on_active_changed)
        self._apply_scale(1.0)

    def show_launcher(self) -> None:
        self._cancel_pending_close()
        if not self.entry.get_text() and self._scope is None:
            self._refresh()
            if not self.get_visible() and not self._present_source:
                # O GNOME centraliza a janela pelo tamanho que ela tem ao aparecer; esperar a lista inicial
                # evita que ela apareça só com a barra e cresça para baixo, fora do centro.
                self._present_source = GLib.timeout_add(PRESENT_WAIT_MS, self._present_now)
                return
        self._present_now()

    def _present_now(self) -> bool:
        if self._present_source:
            GLib.source_remove(self._present_source)
            self._present_source = 0
        if not self.get_visible():
            # Quase transparente até saber o monitor: se for preciso reabrir no tamanho dele, ninguém vê a
            # troca. Com opacidade 0 o GTK não desenha, e sem desenho o GNOME não diz em que monitor ela está.
            self.set_opacity(HIDDEN_OPACITY)
            self._reveal_source = GLib.timeout_add(REVEAL_FALLBACK_MS, self._reveal)
        self.present()
        self.entry.grab_focus()
        self.entry.select_region(0, -1)
        return GLib.SOURCE_REMOVE

    def _reveal(self) -> bool:
        if self._reveal_source:
            GLib.source_remove(self._reveal_source)
            self._reveal_source = 0
        log.debug("revelada")
        self.set_opacity(1)
        return GLib.SOURCE_REMOVE

    def _on_enter_monitor(self, _surface, monitor) -> None:
        factor = monitor_factor(monitor, list(self.get_display().get_monitors()))
        log.debug("monitor %s, escala %s", monitor.get_connector(), factor)
        if factor == self._factor:
            if not self._recentering:
                self._reveal()
            return
        self._apply_scale(factor)
        if self.get_visible():
            GLib.idle_add(self._recenter)
        else:
            self._reveal()

    def _recenter(self) -> bool:
        # O GNOME centraliza a janela só ao mostrá-la; mostrar de novo centraliza já no tamanho novo.
        self._recentering = True
        self.set_visible(False)
        GLib.timeout_add(RECENTER_DELAY_MS, self._show_again)
        return GLib.SOURCE_REMOVE

    def _show_again(self) -> bool:
        log.debug("reaberta no tamanho novo")
        self.present()
        self.entry.grab_focus()
        self._reveal()
        GLib.timeout_add(RECENTER_TIMEOUT_MS, self._end_recentering)
        return GLib.SOURCE_REMOVE

    def _end_recentering(self) -> bool:
        self._recentering = False
        return GLib.SOURCE_REMOVE

    def _apply_scale(self, factor: float) -> None:
        if factor == self._factor:
            return
        self._factor = factor
        self._style.load_from_string(scaled_css(STYLE.read_text(), factor))
        width = round(WINDOW_WIDTH * factor)
        self.set_size_request(width, -1)
        self.set_default_size(width, -1)
        self.scroller.set_max_content_height(round(MAX_LIST_HEIGHT * factor))
        self.search_icon.set_pixel_size(round(SEARCH_ICON_SIZE * factor))
        ResultRow.factor = factor
        if self._results:
            self._rebuild(None)

    def set_translucent(self, translucent: bool) -> None:
        if translucent:
            self.add_css_class("translucent")
        else:
            self.remove_css_class("translucent")

    def hide_launcher(self) -> None:
        self._cancel_pending_close()
        self._show_results_page()
        self.set_visible(False)

    def reset(self) -> None:
        self._clear_query()

    def _on_active_changed(self, *_args) -> None:
        active = self.is_active()
        if self._recentering:
            self._recentering = not active
        elif self._was_active and not active and self.get_visible() and not self._busy_activating:
            self.hide_launcher()
        self._was_active = active


    def _on_text_changed(self, *_args) -> None:
        if self._setting_text:
            return
        text = self.entry.get_text()
        query = parse(text)
        if query.scope and self._scope is None and query.text != text.strip():
            self._set_scope(query.scope)
            self._setting_text = True
            self.entry.set_text(query.text)
            self.entry.set_position(-1)
            self._setting_text = False
            text = query.text
        self._show_results_page()
        self.settings_button.set_visible(not text and self._scope is None)
        self.engine.search(with_scope(self._scope, text))

    def _set_scope(self, scope: str | None) -> None:
        self._scope = scope
        self.settings_button.set_visible(scope is None and not self.entry.get_text())
        label = SCOPE_LABELS.get(scope or "")
        self.scope_chip.set_label(label or "")
        self.scope_chip.set_visible(bool(label))
        self.entry.set_placeholder_text(
            f"Buscar em {label.lower()}" if label else "Buscar")

    def _clear_query(self) -> None:
        self._set_scope(None)
        self.entry.set_text("")

    def _on_results(self, generation: int, results: list[SearchResult], final: bool) -> None:
        if generation != self.engine.generation:
            return
        previous = self._selected_result()
        self._results = results
        self._final = final
        if generation != self._shown_generation:
            self._user_moved = False
        self._shown_generation = generation
        self._rebuild(previous.id if previous and self._user_moved else None)
        if final and self._present_source:
            self._present_now()

    def _rebuild(self, keep_id: str | None) -> None:
        self.results_list.remove_all()
        if not self._results and not self.entry.get_text().strip():
            self.expanded.set_visible(False)
            return
        sections = group(self._results)
        selected_row = None
        first_row = None
        for section in sections:
            for result in section.results:
                row = ResultRow(result, section.title, top_hit=section.title == TOP_HIT_TITLE)
                self.results_list.append(row)
                first_row = first_row or row
                if result.id == keep_id and selected_row is None:
                    selected_row = row
        if first_row is None:
            self.stack.set_visible_child_name("empty")
            self.expanded.set_visible(self._final)
            self._update_footer()
            return
        self.stack.set_visible_child_name("results")
        self.expanded.set_visible(True)
        self._select(selected_row or first_row, scroll=False)
        if selected_row is None:
            self.scroller.get_vadjustment().set_value(0)

    def _header_func(self, row: ResultRow, before: ResultRow | None) -> None:
        if before is None or before.section != row.section:
            row.set_header(section_header(row.section))
        else:
            row.set_header(None)


    def _rows(self, listbox: Gtk.ListBox) -> list[Gtk.ListBoxRow]:
        rows = []
        child = listbox.get_first_child()
        while child is not None:
            if isinstance(child, Gtk.ListBoxRow):
                rows.append(child)
            child = child.get_next_sibling()
        return rows

    def _active_list(self) -> Gtk.ListBox:
        return self.actions_list if self.stack.get_visible_child_name() == "actions" else self.results_list

    def _selected_result(self) -> SearchResult | None:
        row = self.results_list.get_selected_row()
        return row.result if isinstance(row, ResultRow) else None

    def _select(self, row: Gtk.ListBoxRow, scroll: bool = True) -> None:
        listbox = row.get_parent()
        listbox.select_row(row)
        if scroll:
            self._scroll_to(row)
        if listbox is self.results_list:
            self._update_footer()

    def _move(self, delta: int) -> None:
        listbox = self._active_list()
        rows = self._rows(listbox)
        if not rows:
            return
        current = listbox.get_selected_row()
        index = rows.index(current) if current in rows else -1
        index = max(0, min(len(rows) - 1, index + delta))
        if listbox is self.results_list:
            self._user_moved = True
        self._select(rows[index])

    def _scroll_to(self, row: Gtk.ListBoxRow) -> None:
        ok, bounds = row.compute_bounds(self.stack)
        if not ok:
            return
        adj = self.scroller.get_vadjustment()
        top = bounds.get_y()
        bottom = top + bounds.get_height()
        header = row.get_header()
        if header is not None:
            top -= header.get_height()
        if top < adj.get_value():
            adj.set_value(max(0, top - 6))
        elif bottom > adj.get_value() + adj.get_page_size():
            adj.set_value(bottom - adj.get_page_size() + 8)


    def _update_footer(self) -> None:
        if self._status_source:
            return
        result = self._selected_result()
        self.footer_context.remove_css_class("error")
        self.footer_context.remove_css_class("success")
        self.footer_context.set_label(result.category if result else "")
        hints: list[tuple[str, str]] = []
        if self.stack.get_visible_child_name() == "actions":
            hints = [("↵", "Executar"), ("Esc", "Voltar")]
        elif result is not None:
            hints.append(("↵", result.primary_action.label))
            secondary = self._secondary_action(result)
            if secondary:
                hints.append(("Ctrl ↵", secondary.label))
            if len(self._all_actions(result)) > 1:
                hints.append(("Tab", "Ações"))
        self._set_hints(hints)

    def _set_hints(self, hints: list[tuple[str, str]]) -> None:
        while (child := self.footer_hints.get_first_child()) is not None:
            self.footer_hints.remove(child)
        for key, label in hints:
            box = Gtk.Box(spacing=6)
            text = Gtk.Label(label=label)
            text.add_css_class("footer-label")
            keycap = Gtk.Label(label=key)
            keycap.add_css_class("keycap")
            box.append(text)
            box.append(keycap)
            self.footer_hints.append(box)

    def _clear_status(self) -> None:
        if self._status_source:
            GLib.source_remove(self._status_source)
            self._status_source = 0

    def flash_status(self, message: str, kind: str) -> None:
        self._clear_status()
        self.footer_context.remove_css_class("error")
        self.footer_context.remove_css_class("success")
        self.footer_context.add_css_class(kind)
        self.footer_context.set_label(message)
        self.expanded.set_visible(True)

        def clear() -> bool:
            self._status_source = 0
            self._update_footer()
            return GLib.SOURCE_REMOVE

        self._status_source = GLib.timeout_add(2600 if kind == "error" else 1400, clear)


    @staticmethod
    def _secondary_action(result: SearchResult) -> Action | None:
        return next((a for a in result.actions[1:] if a.copy_text is None), None)

    @staticmethod
    def _copy_action(result: SearchResult) -> Action | None:
        return next((a for a in result.actions if a.copy_text is not None), None)

    def _activate_selected(self) -> None:
        if self.stack.get_visible_child_name() == "actions":
            row = self.actions_list.get_selected_row()
            if row is not None:
                self._run_action(row.action)
            return
        result = self._selected_result()
        if result is not None:
            self._activate(result)

    def _activate(self, result: SearchResult, action: Action | None = None) -> None:
        self._run_action(action or result.primary_action, result)

    def _run_action(self, action: Action, result: SearchResult | None = None) -> None:
        result = result or self._selected_result()
        if result is None:
            return
        if action.id == FAVORITE_ACTION:
            self._toggle_favorite(result)
            return
        if action.id == FORGET_ACTION:
            self._forget(result)
            return
        if action.copy_text is not None:
            self._copy(action.copy_text, close=result.kind == "calculation" and action is result.primary_action)
            return
        asyncio.ensure_future(self._launch(result, action))

    def _toggle_favorite(self, result: SearchResult) -> None:
        if not self.engine.can_favorite(result):
            return
        favorite = not self.engine.is_favorite(result)
        self.engine.set_favorite(result, favorite)
        self._show_results_page()
        self._refresh()
        self.flash_status("Adicionado aos favoritos" if favorite else "Removido dos favoritos", "success")

    def _forget(self, result: SearchResult) -> None:
        self.engine.forget(result)
        self._show_results_page()
        self._refresh()

    def _refresh(self) -> None:
        self._user_moved = False
        self.engine.search(with_scope(self._scope, self.entry.get_text()))

    async def _launch(self, result: SearchResult, action: Action) -> None:
        context = self.get_display().get_app_launch_context()
        self._busy_activating = True
        try:
            await self.engine.activate(result, action, context)
        except Exception as exc:
            log.warning("falha ao executar %s em %s: %s", action.id, result.provider, exc)
            message = exc.message if isinstance(exc, GLib.Error) else str(exc)
            self.flash_status(f"Não foi possível {action.label.lower()}: {message}", "error")
            return
        finally:
            self._busy_activating = False
        self.hide_launcher()

    def _copy(self, text: str, close: bool) -> None:
        self.get_display().get_clipboard().set(text)
        self.flash_status("Copiado", "success")
        if close:
            self._close_source = GLib.timeout_add(CLOSE_AFTER_COPY_MS, self._close_later)

    def _close_later(self) -> bool:
        self._close_source = 0
        self.hide_launcher()
        return GLib.SOURCE_REMOVE

    def _cancel_pending_close(self) -> None:
        if self._close_source:
            GLib.source_remove(self._close_source)
            self._close_source = 0

    def _all_actions(self, result: SearchResult) -> list[Action]:
        actions = list(result.actions)
        if self.engine.can_favorite(result):
            label = "Remover dos favoritos" if self.engine.is_favorite(result) else "Adicionar aos favoritos"
            actions.append(Action(FAVORITE_ACTION, label, shortcut="Ctrl D"))
        if result.category == RECENT_TITLE:
            actions.append(Action(FORGET_ACTION, "Remover dos recentes", shortcut="Ctrl Del"))
        return actions

    def _show_actions_page(self) -> None:
        result = self._selected_result()
        if result is None:
            return
        actions = self._all_actions(result)
        if len(actions) < 2:
            return
        self._clear_status()
        self.actions_list.remove_all()
        for action in actions:
            shortcut = action.shortcut
            if action is result.primary_action:
                shortcut = "↵"
            elif action is self._secondary_action(result):
                shortcut = "Ctrl ↵"
            elif action is self._copy_action(result):
                shortcut = "Ctrl C"
            self.actions_list.append(ActionRow(Action(action.id, action.label, action.copy_text, shortcut)))
        self.stack.set_visible_child_name("actions")
        first = self.actions_list.get_row_at_index(0)
        if first is not None:
            self.actions_list.select_row(first)
        self._update_footer()
        self.footer_context.set_label(result.title)

    def _show_results_page(self) -> None:
        if self.stack.get_visible_child_name() == "actions":
            self.stack.set_visible_child_name("results" if self._rows(self.results_list) else "empty")
            self._update_footer()

    def _entry_has_selection(self) -> bool:
        bounds = self.entry.get_selection_bounds()
        if isinstance(bounds, tuple) and len(bounds) == 3:
            return bool(bounds[0])
        return bool(bounds)

    def _on_key_pressed(self, _ctrl, keyval: int, _keycode: int, state: Gdk.ModifierType) -> bool:
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        in_actions = self.stack.get_visible_child_name() == "actions"

        if keyval == Gdk.KEY_Escape:
            if in_actions:
                self._show_results_page()
            elif self.entry.get_text() or self._scope:
                self._clear_query()
            else:
                self.hide_launcher()
            return True
        if keyval == Gdk.KEY_BackSpace and self._scope and not self.entry.get_text():
            self._set_scope(None)
            self.engine.search("")
            return True
        if keyval in (Gdk.KEY_Down, Gdk.KEY_KP_Down) or (ctrl and keyval == Gdk.KEY_n):
            self._move(1)
            return True
        if keyval in (Gdk.KEY_Up, Gdk.KEY_KP_Up) or (ctrl and keyval == Gdk.KEY_p):
            self._move(-1)
            return True
        if keyval in (Gdk.KEY_Page_Down, Gdk.KEY_KP_Page_Down):
            self._move(6)
            return True
        if keyval in (Gdk.KEY_Page_Up, Gdk.KEY_KP_Page_Up):
            self._move(-6)
            return True
        if keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab) or (ctrl and keyval == Gdk.KEY_k):
            if in_actions:
                self._show_results_page()
            else:
                self._show_actions_page()
            return True
        if keyval in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            result = self._selected_result()
            if ctrl and result is not None and not in_actions:
                secondary = self._secondary_action(result)
                if secondary:
                    self._activate(result, secondary)
                return True
            self._activate_selected()
            return True
        if ctrl and keyval in (Gdk.KEY_d, Gdk.KEY_D) and not in_actions:
            result = self._selected_result()
            if result is not None:
                self._toggle_favorite(result)
            return True
        if ctrl and keyval in (Gdk.KEY_Delete, Gdk.KEY_KP_Delete) and not in_actions:
            result = self._selected_result()
            if result is not None and result.category == RECENT_TITLE:
                self._forget(result)
            return True
        if ctrl and keyval == Gdk.KEY_comma:
            self.get_application().show_preferences()
            return True
        if ctrl and keyval == Gdk.KEY_c and not self._entry_has_selection():
            result = self._selected_result()
            action = self._copy_action(result) if result else None
            if action is not None:
                self._copy(action.copy_text, close=False)
                return True
        return False
