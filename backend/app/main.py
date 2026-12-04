import asyncio
from collections import OrderedDict
import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from fastapi.exceptions import RequestValidationError
from app.core.config import settings
from app.database import Base, engine, get_db
from app import models  # noqa: F401 - register all SQLAlchemy models
from app.api.routes import router as core_router
from app.api.integrations import router as integrations_router
from app.api.deployments import router as deployments_router
from app.monitor import monitor_loop
from app.api.notifications import router as notifications_router
from app.notifications.worker import notification_loop

@asynccontextmanager
async def lifespan(app: FastAPI):
    stop_event = asyncio.Event()
    monitor_task = asyncio.create_task(
        monitor_loop(stop_event, settings.monitor_interval_seconds)
    ) if settings.monitor_enabled else None
    app.state.monitor_stop_event = stop_event
    app.state.monitor_task = monitor_task
    notification_task = asyncio.create_task(notification_loop(stop_event)) if not settings.email_configuration_error else None
    app.state.notification_task = notification_task
    try:
        yield
    finally:
        stop_event.set()
        async def settle(task, timeout):
            try:
                await asyncio.wait_for(task, timeout=timeout)
            except (asyncio.TimeoutError, asyncio.CancelledError):
                task.cancel()
        await asyncio.gather(*(settle(task, timeout) for task, timeout in (
            (monitor_task, settings.monitor_timeout_seconds + 2),
            (notification_task, settings.notification_provider_timeout_seconds + 2)) if task))
        engine.dispose()

app = FastAPI(title="DevPilot API", version="1.1.0", lifespan=lifespan,
              debug=False, docs_url=None if settings.production else "/docs",
              redoc_url=None if settings.production else "/redoc")

# Bounded, process-local fixed windows. Global cap remains effective if client
# addresses rotate. Run exactly one Uvicorn worker on the free service.
_rate_windows = OrderedDict()
_global_window = [0, 0]

@app.middleware("http")
async def api_limits(request, call_next):
    if request.url.path != "/health":
        now = int(time.monotonic() // 60)
        if _global_window[0] != now:
            _global_window[:] = [now, 0]
        _global_window[1] += 1
        host = request.client.host if request.client else "unknown"
        key = (host, request.url.path.startswith("/api/auth/"))
        while _rate_windows and next(iter(_rate_windows.values()))[0] != now:
            _rate_windows.popitem(last=False)
        if key not in _rate_windows and len(_rate_windows) >= 4096:
            return JSONResponse({"detail": "Rate limit reached"}, 429, headers={"Retry-After": "60"})
        window = _rate_windows.setdefault(key, [now, 0])
        window[1] += 1
        if _global_window[1] > 600 or window[1] > (20 if key[1] else 120):
            return JSONResponse({"detail": "Rate limit reached"}, 429, headers={"Retry-After": "60"})
    try:
        response = await call_next(request)
    except Exception:
        return JSONResponse({"detail": "Internal server error"}, 500)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "no-store"
    return response

@app.exception_handler(RequestValidationError)
async def safe_validation_error(request, exc):
    # Pydantic's default error response includes raw input (including passwords).
    return JSONResponse({"detail": "Invalid request data"}, status_code=422)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.frontend_origin.split(",")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(core_router)
app.include_router(integrations_router)
app.include_router(deployments_router)
app.include_router(notifications_router)

@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse({"status": "unavailable", "service": "devpilot-api"}, status_code=503)
    return {"status": "ok", "service": "devpilot-api"}
