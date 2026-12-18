from gi.repository import Adw, Gio, Gtk

from nexo.core.history import History
from nexo.core.settings import Settings
from nexo.providers.links import SEARCH_ENGINES

SOURCES = (
    ("files", "Arquivos e pastas", "Pelo índice de arquivos do GNOME"),
    ("shell", "Configurações e outros apps", "Configurações, Caracteres, Relógios e outras buscas do sistema"),
    ("calc", "Calculadora e conversões", None),
    ("links", "Links e pesquisa na web", None),
)


class PreferencesDialog(Adw.PreferencesDialog):
    def __init__(self, settings: Settings, history: History) -> None:
        super().__init__(title="Preferências do Nexo", search_enabled=False)
        self._settings = settings
        self._history = history
        page = Adw.PreferencesPage()
        self.add(page)

        learning = Adw.PreferencesGroup(
            title="Aprender com o uso",
            description="Os itens que você abre com frequência sobem na lista e aparecem "
                        "como recentes. O histórico fica só neste computador.")
        learn_row = Adw.SwitchRow(title="Aprender com o uso", active=settings.learn)
        learn_row.connect("notify::active", self._on_learn_changed)
        learning.add(learn_row)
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

        web = Adw.PreferencesGroup(title="Pesquisa na web")
        self._engine_ids = list(SEARCH_ENGINES)
        names = Gtk.StringList.new([SEARCH_ENGINES[e][0] for e in self._engine_ids])
        engine_row = Adw.ComboRow(title="Buscador", model=names)
        if settings.search_engine in self._engine_ids:
            engine_row.set_selected(self._engine_ids.index(settings.search_engine))
        engine_row.connect("notify::selected", self._on_engine_changed)
        web.add(engine_row)
        page.add(web)

        shortcut = Adw.PreferencesGroup(
            title="Atalho de teclado",
            description="Crie um atalho personalizado com o comando nexo-toggle em "
                        "Configurações → Teclado → Atalhos personalizados.")
        keyboard_row = Adw.ActionRow(title="Abrir configurações de teclado", activatable=True)
        keyboard_row.add_suffix(Gtk.Image.new_from_icon_name("adw-external-link-symbolic"))
        keyboard_row.connect("activated", self._open_keyboard_settings)
        shortcut.add(keyboard_row)
        page.add(shortcut)

    def _on_learn_changed(self, row: Adw.SwitchRow, _pspec) -> None:
        self._settings.learn = row.get_active()
        self._settings.save()

    def _on_engine_changed(self, row: Adw.ComboRow, _pspec) -> None:
        self._settings.search_engine = self._engine_ids[row.get_selected()]
        self._settings.save()

    def _on_clear(self, _button: Gtk.Button) -> None:
        self._history.clear()
        self.add_toast(Adw.Toast(title="Histórico apagado"))

    def _open_keyboard_settings(self, _row: Adw.ActionRow) -> None:
        try:
            Gio.Subprocess.new(["gnome-control-center", "keyboard"], Gio.SubprocessFlags.NONE)
        except Exception:
            self.add_toast(Adw.Toast(title="Não foi possível abrir as Configurações"))
