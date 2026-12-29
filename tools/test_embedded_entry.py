"""test_embedded_entry.py: checks server/embedded_entry.py with a mock service. It needs no files of the game."""
import asyncio
import contextlib
import importlib.util
from pathlib import Path
from types import SimpleNamespace
import unittest

spec = importlib.util.spec_from_file_location('entry', Path(__file__).resolve().parent.parent / 'server' / 'embedded_entry.py')
entry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(entry)


class MockService:
    def __init__(self, port=47000, failure=None):
        self.gate = SimpleNamespace(GateUdp=SimpleNamespace(here=None))
        self.port = port
        self.failure = failure
        self.allow_udp = asyncio.Event()
        self.cancelled = False

    async def main(self):
        try:
            if self.failure:
                raise self.failure
            self.gate.GateUdp.here = SimpleNamespace()
            await self.allow_udp.wait()
            self.gate.GateUdp.here.transport = SimpleNamespace(
                get_extra_info=lambda _: ('127.0.0.1', self.port))
            await asyncio.Event().wait()
        finally:
            self.cancelled = True


class LifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def test_ready_only_after_udp_and_graceful_stop(self):
        service = MockService()
        ready = asyncio.Event()
        stop = asyncio.Event()
        task = asyncio.create_task(entry.run_server(service, 47000, ready.set, stop.is_set))
        try:
            await asyncio.sleep(.08)
            self.assertFalse(ready.is_set())
            service.allow_udp.set()
            await asyncio.wait_for(ready.wait(), 1)
            stop.set()
            await asyncio.wait_for(task, 1)
            self.assertTrue(service.cancelled)
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task

    async def test_startup_failure_never_signals_ready(self):
        service = MockService(failure=OSError('bind failed'))
        ready = asyncio.Event()
        with self.assertRaisesRegex(OSError, 'bind failed'):
            await entry.run_server(service, 47000, ready.set, lambda: False)
        self.assertFalse(ready.is_set())

    async def test_wrong_port_not_ready(self):
        service = MockService(port=47001)
        service.allow_udp.set()
        ready = asyncio.Event()
        stop = asyncio.Event()
        task = asyncio.create_task(entry.run_server(service, 47000, ready.set, stop.is_set))
        try:
            await asyncio.sleep(.12)
            self.assertFalse(ready.is_set())
            stop.set()
            await asyncio.wait_for(task, 1)
            self.assertTrue(service.cancelled)
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task


if __name__ == '__main__':
    unittest.main()
