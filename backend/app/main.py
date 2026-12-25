import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from .actions.system_info import get_metrics
from .api import assistant, contacts, documents, processes, settings, study, timetable
from .auth.routes import router as auth_router
from . import scheduler
from .brain import llm
from .database import init_db
from .security import allowed
from .voice import tts
from .voice.service import voice
from .ws.manager import hub, router as ws_router


async def metrics_loop():
    while True:
        await asyncio.sleep(2)
        if hub.clients:
            await hub.broadcast(get_metrics())


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    hub.set_loop(asyncio.get_running_loop())
    llm.warm_async()                     # if Ollama is running, load its model now (the first answer is then fast)
    scheduler.start()                    # the daily timetable speaks at each entry's time
    voice.startup()                      # get the accurate speech model ready in the background
    task = asyncio.create_task(metrics_loop())
    yield
    task.cancel()
    voice.stop_listening()
    tts.shutdown()


app = FastAPI(title="AIRA.AI Backend", lifespan=lifespan)

@app.middleware("http")
async def lan_guard(request: Request, call_next):
    """This laptop is always allowed. A phone on the Wi-Fi must send the PIN (header X-AIRA-PIN)."""
    client = request.client.host if request.client else ""
    if request.url.path == "/health" or allowed(client, request.headers.get("x-aira-pin")):
        return await call_next(request)
    return JSONResponse({"detail": "Wrong or missing PIN. Enter the PIN shown in the backend window (Settings > PC connection)."},
                        status_code=401)


app.include_router(auth_router)
app.include_router(ws_router)
app.include_router(assistant.router)
app.include_router(contacts.router)
app.include_router(documents.router)
app.include_router(processes.router)
app.include_router(timetable.router)
app.include_router(study.router)
app.include_router(settings.router)


@app.get("/")
def home():
    return {"message": "AIRA.AI backend is running", "docs": "/docs"}


@app.get("/health")
def health():
    return {"status": "ok"}
