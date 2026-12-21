from gi.repository import Adw, Gtk

from nexo.core import shortcut
from nexo.core.history import History
from nexo.core.settings import Settings
from nexo.providers.notes import NotePlain
from nexo.providers.links import SEARCH_ENGINES
from nexo.ui.shortcut_dialog import ShortcutDialog, accel_label

SOURCES = (
    ("files", "Arquivos e pastas", "Pelo nome, no índice de arquivos do GNOME"),
    ("notes", "Notas", "Criar notas do NotePlain com nota:"),
    ("documents", "Conteúdo dos documentos", "Texto dentro de PDFs, textos e planilhas, a partir de 4 letras"),
    ("shell", "Configurações e outros apps", "Configurações, Caracteres, Relógios e outras buscas do sistema"),
    ("calc", "Calculadora e conversões", None),
    ("links", "Links e pesquisa na web", None),
)


class PreferencesWindow(Adw.ApplicationWindow):
    def __init__(self, app: Adw.Application, settings: Settings, history: History,
                 noteplain: NotePlain) -> None:
        super().__init__(application=app, title="Preferências do Nexo",
                         default_width=560, default_height=720)
        self._settings = settings
        self._history = history
        page = Adw.PreferencesPage()
        self._toasts = Adw.ToastOverlay(child=page)
        view = Adw.ToolbarView(content=self._toasts)
        view.add_top_bar(Adw.HeaderBar())
        self.set_content(view)
        close = Gtk.ShortcutController(scope=Gtk.ShortcutScope.MANAGED)
        close.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string("Escape|<Control>w"),
                                        action=Gtk.NamedAction.new("window.close")))
        self.add_controller(close)
        page.add(self._shortcut_group())

        appearance = Adw.PreferencesGroup(title="Aparência")
        translucent_row = Adw.SwitchRow(title="Fundo translúcido", active=settings.translucent,
                                        subtitle="Deixa ver as janelas atrás do Nexo")
        translucent_row.connect("notify::active", self._on_translucent_changed)
        appearance.add(translucent_row)
        page.add(appearance)

        web = Adw.PreferencesGroup(title="Pesquisa na web")
        self._engine_ids = list(SEARCH_ENGINES)
        names = Gtk.StringList.new([SEARCH_ENGINES[e][0] for e in self._engine_ids])
        engine_row = Adw.ComboRow(title="Buscador padrão", model=names)
        if settings.search_engine in self._engine_ids:
            engine_row.set_selected(self._engine_ids.index(settings.search_engine))
        engine_row.connect("notify::selected", self._on_engine_changed)
        web.add(engine_row)
        page.add(web)

        learning = Adw.PreferencesGroup(
            title="Aprender com o uso",
            description="Os itens que você abre com frequência sobem na lista e aparecem "
                        "como recentes. O histórico fica só neste computador.")
        learn_row = Adw.SwitchRow(title="Aprender com o uso", active=settings.learn)
        learn_row.connect("notify::active", self._on_learn_changed)
        learning.add(learn_row)
        keep_row = Adw.SwitchRow(title="Manter a última busca", active=settings.keep_query,
                                 subtitle="Ao reabrir, o texto digitado continua no campo")
        keep_row.connect("notify::active", self._on_keep_query_changed)
        learning.add(keep_row)
        clear_row = Adw.ActionRow(title="Limpar histórico",
                                  subtitle="Os favoritos são mantidos")
        self._clear_button = Gtk.Button(label="Limpar", valign=Gtk.Align.CENTER)
        self._clear_button.add_css_class("destructive-action")
        self._clear_button.connect("clicked", self._on_clear)
        clear_row.add_suffix(self._clear_button)
        learning.add(clear_row)
        page.add(learning)

        sources = Adw.PreferencesGroup(title="Fontes de busca",
                                       description="Os aplicativos aparecem sempre.")
        for provider_id, title, subtitle in SOURCES:
            row = Adw.SwitchRow(title=title, active=settings.source_enabled(provider_id))
            if subtitle:
                row.set_subtitle(subtitle)
            row.connect("notify::active",
                        lambda r, _p, pid=provider_id: settings.set_source_enabled(pid, r.get_active()))
            sources.add(row)
        page.add(sources)
        page.add(self._integrations_group(noteplain))

    def _integrations_group(self, noteplain: NotePlain) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup(title="Integrações")
        row = Adw.SwitchRow(title="NotePlain", active=self._settings.noteplain,
                            subtitle="Abrir as notas de ~/Notes no NotePlain")
        app = noteplain.app()
        if app is None:
            row.set_subtitle("Instale o NotePlain para abrir as notas nele")
            row.set_sensitive(False)
        elif not noteplain.opens_files(app):
            row.set_subtitle("Atualize o NotePlain para a versão 0.2.0 ou mais nova")
            row.set_sensitive(False)
        row.connect("notify::active", self._on_noteplain_changed)
        group.add(row)
        return group

    def _on_translucent_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        self._settings.translucent = row.get_active()
        self._settings.save()

    def _on_noteplain_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        self._settings.noteplain = row.get_active()
        self._settings.save()

    def _shortcut_group(self) -> Adw.PreferencesGroup:
        group = Adw.PreferencesGroup(title="Atalho de teclado")
        if not shortcut.available():
            group.set_description("Crie um atalho nas configurações de teclado do sistema "
                                  "com o comando nexo-toggle.")
            return group
        self._shortcut_row = Adw.ActionRow(title="Abrir o Nexo", activatable=True)
        self._shortcut_label = Gtk.Label(valign=Gtk.Align.CENTER)
        self._shortcut_label.add_css_class("keycap")
        self._shortcut_row.add_suffix(self._shortcut_label)
        self._shortcut_row.connect("activated", lambda _r: self._choose_shortcut())
        clear = Gtk.Button(icon_name="edit-clear-symbolic", valign=Gtk.Align.CENTER,
                           tooltip_text="Remover atalho")
        clear.add_css_class("flat")
        clear.connect("clicked", lambda _b: self._apply_shortcut(None))
        self._shortcut_clear = clear
        self._shortcut_row.add_suffix(clear)
        group.add(self._shortcut_row)
        self._refresh_shortcut()
        return group

    def _refresh_shortcut(self) -> None:
        accel = shortcut.current()
        self._shortcut_label.set_label(accel_label(accel))
        self._shortcut_clear.set_visible(accel is not None)
        self._shortcut_row.set_subtitle("" if accel else "Clique para definir")

    def _choose_shortcut(self) -> None:
        ShortcutDialog(self._on_shortcut_chosen).present(self)

    def _on_shortcut_chosen(self, accel: str) -> None:
        conflicts = shortcut.conflicts(accel)
        if not conflicts:
            self._apply_shortcut(accel)
            return
        uses = "\n".join(f"• {c.description}" for c in conflicts)
        dialog = Adw.AlertDialog(
            heading=f"{accel_label(accel)} já está em uso",
            body=f"{uses}\n\nSubstituir faz essa combinação abrir o Nexo e desativa o uso atual.")
        dialog.add_response("cancel", "Cancelar")
        dialog.add_response("replace", "Substituir")
        dialog.set_response_appearance("replace", Adw.ResponseAppearance.DESTRUCTIVE)
        dialog.set_close_response("cancel")

        def on_response(_dialog, response: str) -> None:
            if response == "replace":
                for conflict in conflicts:
                    shortcut.release(conflict)
                self._apply_shortcut(accel)
        dialog.connect("response", on_response)
        dialog.present(self)

    def _apply_shortcut(self, accel: str | None) -> None:
        shortcut.set_binding(accel)
        self._refresh_shortcut()
        self._toasts.add_toast(Adw.Toast(title="Atalho salvo" if accel else "Atalho removido"))

    def _on_learn_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        self._settings.learn = row.get_active()
        self._settings.save()

    def _on_keep_query_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        self._settings.keep_query = row.get_active()
        self._settings.save()

    def _on_engine_changed(self, row: Adw.ComboRow, _pspec) -> None:
        self._settings.search_engine = self._engine_ids[row.get_selected()]
        self._settings.save()

    def _on_clear(self, _button: Gtk.Button) -> None:
        self._history.clear()
        self._toasts.add_toast(Adw.Toast(title="Histórico apagado"))
