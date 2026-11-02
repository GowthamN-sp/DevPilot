import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.database import Base, engine
from app import models  # noqa: F401 - register all SQLAlchemy models
from app.api.routes import router as core_router
from app.api.integrations import router as integrations_router
from app.api.deployments import router as deployments_router
from app.monitor import monitor_loop

@asynccontextmanager
async def lifespan(app: FastAPI):
    stop_event = asyncio.Event()
    monitor_task = asyncio.create_task(
        monitor_loop(stop_event, settings.monitor_interval_seconds)
    )
    app.state.monitor_stop_event = stop_event
    app.state.monitor_task = monitor_task
    try:
        yield
    finally:
        stop_event.set()
        await monitor_task

app = FastAPI(title="DevPilot API", version="1.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(core_router)
app.include_router(integrations_router)
app.include_router(deployments_router)

@app.get("/health")
def health():
    return {"status": "ok", "service": "devpilot-api"}
