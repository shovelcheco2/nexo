import asyncio


async def cancellable(operation):
    # O asyncio cancela com cancel(msg=...), que as operações do PyGObject recusam: esperadas direto, elas
    # ignoram o cancelamento e o limite de tempo.
    finished = asyncio.get_running_loop().create_future()

    def on_done(_operation) -> None:
        if finished.done():
            # Lido só para o PyGObject não registrar o "Operation was cancelled" como erro esquecido.
            operation.exception()
        else:
            finished.set_result(None)

    operation.add_done_callback(on_done)
    try:
        await finished
    except asyncio.CancelledError:
        operation.cancel()
        raise
    return operation.result()
