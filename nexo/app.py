import asyncio
import logging
import os
import warnings

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.events import GLibEventLoopPolicy  # noqa: E402
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from nexo import APP_ID, APP_NAME, __version__  # noqa: E402
from nexo.core.engine import Engine  # noqa: E402
from nexo.core.history import History  # noqa: E402
from nexo.core.settings import Settings  # noqa: E402
from nexo.providers.applications import ApplicationsProvider  # noqa: E402
from nexo.providers.calculator import CalculatorProvider  # noqa: E402
from nexo.providers.commands import Command, CommandsProvider  # noqa: E402
from nexo.providers.documents import DocumentsProvider  # noqa: E402
from nexo.providers.duplex import Duplex  # noqa: E402
from nexo.providers.files import FilesProvider  # noqa: E402
from nexo.providers.links import LinksProvider  # noqa: E402
from nexo.providers.notes import NotePlain, NotesProvider  # noqa: E402
from nexo.providers.shell_search import ShellSearchProvider  # noqa: E402
from nexo.ui.preferences import PreferencesWindow  # noqa: E402
from nexo.ui.window import LauncherWindow  # noqa: E402

log = logging.getLogger(__name__)
STYLE_PATH = os.path.join(os.path.dirname(__file__), "ui", "style.css")


class LauncherApp(Adw.Application):
    def __init__(self) -> None:
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window: LauncherWindow | None = None
        self.preferences: PreferencesWindow | None = None
        self.settings = Settings()
        self.noteplain = NotePlain(self.settings)
        duplex = Duplex()
        self.history = History()
        self.apps = ApplicationsProvider()
        commands = CommandsProvider([
            Command("preferences", "Preferências do Nexo", ("configurações", "ajustes", "nexo"),
                    "preferences-system-symbolic", self.show_preferences),
        ])
        self.providers = [self.apps, CalculatorProvider(), LinksProvider(self.settings),
                          FilesProvider(self.noteplain, duplex), DocumentsProvider(self.noteplain, duplex), ShellSearchProvider(),
                          NotesProvider(self.noteplain), commands]
        self.add_main_option("toggle", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Mostra ou oculta a janela", None)
        self.add_main_option("preferencias", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Abre as preferências", None)
        self.add_main_option("quit", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Encerra a instância residente", None)
        self.add_main_option("version", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE,
                             "Mostra a versão", None)

    def do_handle_local_options(self, options: GLib.VariantDict) -> int:
        if options.contains("version"):
            print(f"{APP_NAME} {__version__}")
            return 0
        return -1

    def do_startup(self) -> None:
        Adw.Application.do_startup(self)
        self.hold()
        # Expostas no D-Bus para o atalho usar `gapplication action`, sem
        # pagar a importação do PyGObject a cada toque.
        for name, callback in (("toggle", self._on_toggle_action), ("quit", self._on_quit_action),
                               ("preferences", lambda *_: self.show_preferences())):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", callback)
            self.add_action(action)

        css = Gtk.CssProvider()
        css.load_from_path(STYLE_PATH)
        Gtk.StyleContext.add_provider_for_display(
            Gdk.Display.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.apps.preload()
        self.window = LauncherWindow(
            self, lambda on_update: Engine(self.providers, on_update, self.history, self.settings))
        self.window.realize()

    def do_activate(self) -> None:
        self.show_preferences()

    def _on_toggle_action(self, *_args) -> None:
        self.toggle()

    def _on_quit_action(self, *_args) -> None:
        self.release()
        self.quit()

    def toggle(self, show_only: bool = False) -> None:
        if not show_only and self.window.is_visible():
            self.window.hide_launcher()
        else:
            self.window.set_translucent(self.settings.translucent)
            self.window.show_launcher()

    def show_preferences(self) -> None:
        self.window.hide_launcher()
        if self.preferences is None:
            self.preferences = PreferencesWindow(self, self.settings, self.history, self.noteplain)
            self.preferences.connect("close-request", self._on_preferences_closed)
        self.preferences.present()

    def _on_preferences_closed(self, _window) -> bool:
        self.preferences = None
        return False

    def do_command_line(self, command_line: Gio.ApplicationCommandLine) -> int:
        options = command_line.get_options_dict()
        if options.contains("quit"):
            self.activate_action("quit", None)
        elif options.contains("preferencias"):
            self.show_preferences()
        else:
            self.toggle(show_only=not options.contains("toggle"))
        return 0


def main(argv: list[str]) -> int:
    logging.basicConfig(level=logging.DEBUG if GLib.getenv("NEXO_DEBUG") else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        asyncio.set_event_loop_policy(GLibEventLoopPolicy())
    return LauncherApp().run(argv)
