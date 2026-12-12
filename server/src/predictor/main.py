from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.gzip import GZipMiddleware

from predictor.api.errors import register_error_handlers
from predictor.api.router import api_router
from predictor.api.warmup import warm_predictions
from predictor.db.engine import create_db_engine, make_session_factory
from predictor.inference.store import ModelStore
from predictor.logging_setup import configure_logging
from predictor.settings import Settings, get_settings
from predictor.sync.factory import create_sync_runner
from predictor.sync.scheduler import SyncScheduler
from predictor.web import SecurityHeadersMiddleware, mount_frontend

GZIP_MINIMUM_SIZE = 1000
SECONDS_PER_MINUTE = 60


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings: Settings = app.state.settings
    if not settings.sync_enabled:
        try:
            yield
        finally:
            app.state.engine.dispose()
        return
    runner = create_sync_runner(settings)

    def sync_then_warm() -> None:
        runner.run_cycle()
        warm_predictions(app)

    scheduler = SyncScheduler(
        sync_then_warm,
        settings.sync_interval_minutes * SECONDS_PER_MINUTE,
        settings.sync_startup_delay_seconds,
    )
    scheduler.start()
    try:
        yield
    finally:
        await scheduler.stop()
        runner.close()
        app.state.engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)
    app = FastAPI(
        title="predictor",
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.add_middleware(GZipMiddleware, minimum_size=GZIP_MINIMUM_SIZE)
    app.add_middleware(SecurityHeadersMiddleware)
    app.state.engine = create_db_engine(settings.database_url)
    app.state.session_factory = make_session_factory(app.state.engine)
    app.state.model_store = ModelStore(settings.model_dir)
    app.state.model_store.current()

    @app.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(api_router, prefix="/api")
    register_error_handlers(app)
    mount_frontend(app, settings)
    return app
