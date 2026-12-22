import asyncio
import time

import pytest
from gi.events import GLibEventLoop
from gi.repository import Gio, GLib

from nexo.core.gio import cancellable


def run(coro):
    loop = GLibEventLoop(GLib.MainContext.new())
    errors = []
    loop.set_exception_handler(lambda _loop, context: errors.append(context["message"]))
    try:
        result = loop.run_until_complete(coro)
    finally:
        loop.close()
    assert errors == []
    return result


async def sleep_process():
    process = Gio.Subprocess.new(["sleep", "2"], Gio.SubprocessFlags.NONE)
    try:
        await cancellable(process.wait_async())
    finally:
        process.force_exit()


def test_returns_result_and_raises_gio_error():
    async def scenario():
        info = await cancellable(Gio.File.new_for_path("/").query_info_async(
            "standard::type", Gio.FileQueryInfoFlags.NONE, GLib.PRIORITY_DEFAULT))
        assert info.get_file_type() == Gio.FileType.DIRECTORY
        with pytest.raises(GLib.Error):
            await cancellable(Gio.File.new_for_path("/nao-existe").query_info_async(
                "standard::type", Gio.FileQueryInfoFlags.NONE, GLib.PRIORITY_DEFAULT))
    run(scenario())


def test_timeout_interrupts_operation():
    async def scenario():
        started = time.monotonic()
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(sleep_process(), 0.1)
        assert time.monotonic() - started < 1
        await asyncio.sleep(0.05)
    run(scenario())


def test_cancel_reaches_gathered_operations():
    async def scenario():
        task = asyncio.ensure_future(asyncio.wait_for(asyncio.gather(sleep_process(), sleep_process()), 5))
        await asyncio.sleep(0.05)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0.05)
    run(scenario())
