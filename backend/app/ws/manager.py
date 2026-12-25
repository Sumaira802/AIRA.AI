import asyncio

from fastapi import APIRouter, WebSocket

from ..state import snapshot


class Hub:
    def __init__(self):
        self.clients: set = set()
        self.loop = None
        self.model = {"status": "idle", "detail": ""}
        self.engine = ""

    def set_loop(self, loop):
        self.loop = loop

    async def broadcast(self, event: dict):
        for ws in list(self.clients):
            try:
                await ws.send_json(event)
            except Exception:
                self.clients.discard(ws)

    def emit(self, event: dict):
        """Thread-safe: can be called from the microphone / worker threads."""
        loop = self.loop
        if loop is None or not loop.is_running():
            return
        try:
            asyncio.run_coroutine_threadsafe(self.broadcast(event), loop)
        except RuntimeError:
            pass


hub = Hub()


def emit_state():
    hub.emit(snapshot())


router = APIRouter()


@router.websocket("/ws")
async def ws_endpoint(ws: WebSocket):
    from ..security import allowed

    if not allowed(ws.client.host if ws.client else "", ws.query_params.get("pin")):
        await ws.close(code=1008)                       # phone without the right PIN
        return
    await ws.accept()
    hub.clients.add(ws)
    try:
        await ws.send_json(snapshot())
        await ws.send_json({"type": "model", **hub.model})
        await ws.send_json({"type": "engine", "name": hub.engine})
        while True:
            await ws.receive_text()
    except Exception:
        pass
    finally:
        hub.clients.discard(ws)
