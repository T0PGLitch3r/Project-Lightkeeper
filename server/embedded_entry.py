"""Run the existing local server in an embedded CPython interpreter.

The host passes two process-local Windows event handles. No child process is
needed. Use an independent runtime/save directory for the compatibility test.
"""
import os
from pathlib import Path
import sys

# Keep directory handles alive so bundled extension dependencies can resolve.
_dll_dirs = []
if os.name == "nt":
    _python_home = Path(__file__).resolve().parent.parent / "python"
    for _directory in (_python_home, _python_home / "DLLs"):
        if _directory.is_dir():
            _dll_dirs.append(os.add_dll_directory(str(_directory)))

import asyncio


async def run_server(server, port, ready, stopping):
    """Signal only after the existing UDP endpoint has initialized.

    drserver.main binds TCP first and then creates the gate UDP endpoint.
    Inspect its own transport rather than probing or redirecting network traffic.
    """
    task = asyncio.create_task(server.main())
    signalled = False
    try:
        while not stopping():
            if task.done():
                await task  # propagate startup errors to Python's stderr
                raise RuntimeError('server main returned unexpectedly')
            gate = server.gate.GateUdp.here
            transport = getattr(gate, 'transport', None)
            if not signalled and transport is not None:
                address = transport.get_extra_info('sockname')
                if address == ('127.0.0.1', port):
                    ready()
                    signalled = True
            await asyncio.sleep(0.05)
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)


def main(argv):
    import ctypes
    if len(argv) != 4:
        raise ValueError('expected runtime directory, port, ready event, stop event')
    runtime = Path(argv[0]).resolve()
    port = int(argv[1])
    if not 1 <= port <= 65535:
        raise ValueError('invalid local port')
    runtime.mkdir(parents=True, exist_ok=True)
    # Keep the original save untouched. The server still reads the prepared
    # tables and existing content from the project's normal runtime folder.
    os.environ['DRGATE_DB'] = str(runtime / 'gate_db.json')
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import drserver
    import mods
    import store
    # The game's /sdcard is in this folder, too, and not in the project's runtime: that is where the client's half of the mods writes.
    sdcard = runtime / 'sdcard'
    mods.PAD = True
    mods.FRESH_NAMES, mods.LOADED = str(sdcard / 'lightkeeper_names.json'), str(sdcard / 'lightkeeper_world.json')
    if (sdcard / 'lightkeeper_store.json').exists() or not os.path.exists(store.WARES):
        store.WARES = str(sdcard / 'lightkeeper_store.json')
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.SetEvent.argtypes = [ctypes.c_void_p]
    k32.SetEvent.restype = ctypes.c_int
    k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.WaitForSingleObject.restype = ctypes.c_uint32
    ready_event, stop_event = (ctypes.c_void_p(int(v)) for v in argv[2:])

    def ready():
        if not k32.SetEvent(ready_event):
            raise ctypes.WinError(ctypes.get_last_error())
        print('embedded server: ready', flush=True)

    def stopping():
        status = k32.WaitForSingleObject(stop_event, 0)
        if status not in (0, 258):
            raise ctypes.WinError(ctypes.get_last_error())
        return status == 0

    sys.argv = [str(Path(drserver.__file__).resolve()), '--port', str(port),
                '--log', str(runtime / 'server.log')]
    try:
        asyncio.run(run_server(drserver, port, ready, stopping))
    finally:
        if drserver.LOG:
            drserver.LOG.close()


if __name__ == '__main__':
    main(sys.argv[1:])
