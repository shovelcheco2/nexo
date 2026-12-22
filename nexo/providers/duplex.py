import math
import time

from gi.repository import Gio, GLib

from nexo.core.gio import cancellable

NAME = "io.github.shovelcheco2.Duplex.Service"
PATH = "/io/github/shovelcheco2/Duplex/Share"
INTERFACE = "io.github.shovelcheco2.Duplex.Share1"
VERSION = 1
OUTDATED = "esta versão do Duplex não recebe arquivos do Nexo"
TIMEOUT_MS = 5000
RECHECK_S = 30
ERRORS = {
    "NoDevice": "nenhum celular pareado no Duplex",
    "AmbiguousDevice": "há mais de um celular pareado no Duplex",
    "NotConnected": "o celular não está conectado",
    "NotFound": "o arquivo foi movido ou removido",
}


def error_message(error: GLib.Error) -> str:
    remote = Gio.DBusError.get_remote_error(error) or ""
    known = ERRORS.get(remote.rpartition(".")[2])
    if known:
        return known
    if remote in ("org.freedesktop.DBus.Error.ServiceUnknown", "org.freedesktop.DBus.Error.NoReply"):
        return "o Duplex não respondeu"
    # O serviço existe desde o Duplex 0.1, mas o objeto do contrato só nas versões que o implementam.
    if remote in ("org.freedesktop.DBus.Error.UnknownObject", "org.freedesktop.DBus.Error.UnknownInterface",
                  "org.freedesktop.DBus.Error.UnknownMethod"):
        return OUTDATED
    return error.message


class Duplex:
    def __init__(self, bus: Gio.DBusConnection | None = None) -> None:
        self._connection = bus
        self._checked_at = -math.inf
        self._present = False

    async def present(self) -> bool:
        # Só olha se o nome existe: perguntar ao serviço o ativaria a cada busca.
        now = time.monotonic()
        if now - self._checked_at < RECHECK_S:
            return self._present
        self._checked_at = now
        try:
            bus = await self._bus()
            owned = await self._dbus(bus, "NameHasOwner", GLib.Variant("(s)", (NAME,)))
            self._present = owned[0] or NAME in (await self._dbus(bus, "ListActivatableNames", None))[0]
        except GLib.Error:
            self._present = False
        return self._present

    async def send_files(self, uris: list[str]) -> list[str]:
        bus = await self._bus()
        try:
            props = (await bus.call(
                NAME, PATH, "org.freedesktop.DBus.Properties", "GetAll",
                GLib.Variant("(s)", (INTERFACE,)), GLib.VariantType("(a{sv})"),
                Gio.DBusCallFlags.NONE, TIMEOUT_MS)).unpack()[0]
            if props.get("Version") != VERSION or "send-files" not in props.get("Capabilities", ()):
                raise RuntimeError(OUTDATED)
            reply = await bus.call(
                NAME, PATH, INTERFACE, "SendFiles",
                GLib.Variant("(assa{sv})", (uris, "", {})), GLib.VariantType("(as)"),
                Gio.DBusCallFlags.NONE, TIMEOUT_MS)
        except GLib.Error as error:
            self._checked_at = -math.inf
            raise RuntimeError(error_message(error)) from error
        return reply.unpack()[0]

    async def _bus(self) -> Gio.DBusConnection:
        return self._connection or await cancellable(Gio.bus_get(Gio.BusType.SESSION))

    @staticmethod
    async def _dbus(bus: Gio.DBusConnection, method: str, args: GLib.Variant | None) -> tuple:
        reply = await cancellable(bus.call(
            "org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus", method,
            args, None, Gio.DBusCallFlags.NONE, TIMEOUT_MS))
        return reply.unpack()
