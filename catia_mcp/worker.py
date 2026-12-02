"""One serialized STA thread. A timed-out COM call cannot be cancelled safely."""
import asyncio
import queue
import threading
from concurrent.futures import Future
from catia_mcp.reliability import CADFailure

class STAWorker:
    def __init__(self):
        self.queue=queue.Queue()
        self.unknown=False
        self.thread=threading.Thread(target=self._run,name='CATIA-STA',daemon=True)
        self.thread.start()

    def _run(self):
        try:
            import pythoncom
        except ImportError:
            pythoncom=None
        if pythoncom: pythoncom.CoInitialize()
        try:
            while True:
                entry=self.queue.get()
                if entry is None: break
                fn,future=entry
                if future.set_running_or_notify_cancel():
                    try: future.set_result(fn())
                    except BaseException as exc: future.set_exception(exc)
                if pythoncom: pythoncom.PumpWaitingMessages()
        finally:
            if pythoncom: pythoncom.CoUninitialize()

    async def call(self,fn,timeout=120):
        if self.unknown:
            raise CADFailure('SESSION_STATE_UNKNOWN','An earlier call timed out or was cancelled. Inspect CATIA and restart the MCP before further operations.')
        future=Future(); self.queue.put((fn,future))
        try:
            return await asyncio.wait_for(asyncio.shield(asyncio.wrap_future(future)),timeout)
        except (asyncio.TimeoutError, asyncio.CancelledError) as exc:
            self.unknown=True
            future.cancel()  # cancels only if not started; never asserts COM cancellation
            if isinstance(exc,asyncio.CancelledError): raise
            raise CADFailure('COM_TIMEOUT','COM completion is unknown. Do not retry blindly; inspect CATIA and restart MCP.') from exc

    def close(self):
        self.queue.put(None)
