import asyncio

import pytest
from gi.events import GLibEventLoopPolicy
from gi.repository import Gio, GLib

from nexo.providers import duplex as duplex_module
from nexo.providers.duplex import INTERFACE, NAME, PATH, Duplex
from nexo.providers.files import FilePayload, FilesProvider, build_result

XML = f"""
<node>
  <interface name="{INTERFACE}">
    <property name="Version" type="u" access="read"/>
    <property name="Capabilities" type="as" access="read"/>
    <method name="SendFiles">
      <arg name="uris" type="as" direction="in"/>
      <arg name="device" type="s" direction="in"/>
      <arg name="options" type="a{{sv}}" direction="in"/>
      <arg name="transfer_ids" type="as" direction="out"/>
    </method>
  </interface>
</node>
"""


class FakeDuplex:
    def __init__(self, connection, version=1, capabilities=("send-files",), error=None):
        self.version = version
        self.capabilities = list(capabilities)
        self.error = error
        self.calls = []
        info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
        connection.register_object_with_closures2(PATH, info, self._call, self._get, None)
        self.owner = Gio.bus_own_name_on_connection(connection, NAME, Gio.BusNameOwnerFlags.NONE, None, None)

    def _call(self, _conn, _sender, _path, _iface, method, params, invocation):
        uris, device, _options = params.unpack()
        self.calls.append((method, uris, device))
        if self.error:
            invocation.return_dbus_error(f"io.github.shovelcheco2.Duplex.Error.{self.error}", "x")
        else:
            invocation.return_value(GLib.Variant("(as)", ([f"t{i}" for i in range(len(uris))],)))

    def _get(self, _conn, _sender, _path, _iface, name):
        if name == "Version":
            return GLib.Variant("u", self.version)
        return GLib.Variant("as", self.capabilities)


BUS_CONFIG = """<busconfig>
  <type>session</type>
  <listen>unix:tmpdir=/tmp</listen>
  <auth>EXTERNAL</auth>
  <policy context="default"><allow send_destination="*"/><allow receive_sender="*"/><allow own="*"/></policy>
</busconfig>"""


@pytest.fixture
def bus(tmp_path):
    # Sem <servicedir>: com a configuração de sessão padrão, o Duplex instalado seria ativado no teste.
    config = tmp_path / "bus.conf"
    config.write_text(BUS_CONFIG)
    daemon = Gio.Subprocess.new(
        ["dbus-daemon", f"--config-file={config}", "--nofork", "--print-address"],
        Gio.SubprocessFlags.STDOUT_PIPE)
    address = Gio.DataInputStream.new(daemon.get_stdout_pipe()).read_line_utf8(None)[0]
    connection = Gio.DBusConnection.new_for_address_sync(
        address,
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION)
    yield connection
    connection.close_sync()
    daemon.force_exit()
    daemon.wait()


def run(coro):
    loop = GLibEventLoopPolicy().new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


async def settle():
    await asyncio.sleep(0.05)


def file_info(kind=Gio.FileType.REGULAR, name="foto.jpg"):
    info = Gio.FileInfo()
    info.set_file_type(kind)
    info.set_display_name(name)
    return info


def test_send_action_only_with_duplex_and_after_reveal():
    uri = "file:///home/u/foto.jpg"
    assert [a.id for a in build_result(uri, file_info(), 0.5).actions] == ["open", "reveal", "copy-path"]
    ids = [a.id for a in build_result(uri, file_info(), 0.5, send=True).actions]
    assert ids == ["open", "reveal", "copy-path", "send"]
    folder = build_result("file:///home/u/pasta", file_info(Gio.FileType.DIRECTORY, "pasta"), 0.5, send=True)
    assert "send" not in [a.id for a in folder.actions]


def test_absent_duplex_is_not_present(bus):
    assert run(Duplex(bus).present()) is False


def test_present_when_name_is_owned(bus):
    async def scenario():
        FakeDuplex(bus)
        await settle()
        return await Duplex(bus).present()
    assert run(scenario()) is True


def test_presence_is_cached(bus, monkeypatch):
    async def scenario():
        duplex = Duplex(bus)
        assert await duplex.present() is False
        FakeDuplex(bus)
        await settle()
        assert await duplex.present() is False
        monkeypatch.setattr(duplex_module, "RECHECK_S", 0)
        assert await duplex.present() is True
    run(scenario())


@pytest.mark.parametrize("name", ["foto com espaço.jpg", "ação#1.pdf", "-r.txt", "nova\nlinha.txt"])
def test_send_passes_exact_uri(bus, tmp_path, name):
    path = tmp_path / name
    path.write_text("x")
    uri = Gio.File.new_for_path(str(path)).get_uri()

    async def scenario():
        fake = FakeDuplex(bus)
        await settle()
        provider = FilesProvider(duplex=Duplex(bus))
        result = build_result(uri, file_info(name=name), 0.5, send=True)
        send = next(a for a in result.actions if a.id == "send")
        await provider.activate(result, send, None)
        return fake.calls
    assert run(scenario()) == [("SendFiles", [uri], "")]


@pytest.mark.parametrize("error, message", [
    ("NoDevice", "nenhum celular pareado no Duplex"),
    ("AmbiguousDevice", "há mais de um celular pareado no Duplex"),
    ("NotConnected", "o celular não está conectado"),
])
def test_service_errors_become_messages(bus, error, message):
    async def scenario():
        FakeDuplex(bus, error=error)
        await settle()
        await Duplex(bus).send_files(["file:///x"])
    with pytest.raises(RuntimeError, match=message):
        run(scenario())


@pytest.mark.parametrize("version, capabilities", [(2, ["send-files"]), (1, ["send-text"])])
def test_incompatible_duplex_is_refused(bus, version, capabilities):
    async def scenario():
        fake = FakeDuplex(bus, version=version, capabilities=capabilities)
        await settle()
        try:
            await Duplex(bus).send_files(["file:///x"])
        finally:
            assert fake.calls == []
    with pytest.raises(RuntimeError, match="não recebe arquivos"):
        run(scenario())


def test_duplex_without_contract_is_refused(bus):
    async def scenario():
        bus.register_object_with_closures2("/io/github/shovelcheco2/Duplex/Service",
                                           Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0], None, None, None)
        Gio.bus_own_name_on_connection(bus, NAME, Gio.BusNameOwnerFlags.NONE, None, None)
        await settle()
        await Duplex(bus).send_files(["file:///x"])
    with pytest.raises(RuntimeError, match="não recebe arquivos"):
        run(scenario())


def test_missing_service_fails_with_message(bus):
    with pytest.raises(RuntimeError, match="Duplex não respondeu"):
        run(Duplex(bus).send_files(["file:///x"]))


def test_moved_file_is_not_sent(bus):
    async def scenario():
        fake = FakeDuplex(bus)
        await settle()
        result = build_result("file:///nao/existe.txt", file_info(), 0.5, send=True)
        with pytest.raises(RuntimeError, match="movido"):
            await FilesProvider(duplex=Duplex(bus)).activate(result, result.actions[-1], None)
        return fake.calls
    assert run(scenario()) == []


def test_payload_keeps_uri():
    assert build_result("file:///a%20b", file_info(), 0.1).payload == FilePayload("file:///a%20b")
