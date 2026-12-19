import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncEngine

from app.database import BACKEND_DIR, make_engine, upgrade_database
from app.errors import AppError
from app.logs import configure_logging
from app.routers import (
    accounts,
    cars,
    goals,
    history,
    interest,
    investments,
    overview,
    projection,
    rates,
    subscriptions,
    transactions,
)
from app.services.investments import sync_daily

# The built frontend, present only in the Docker image.
STATIC_DIR = BACKEND_DIR / "static"

logger = logging.getLogger(__name__)


def create_app(engine: AsyncEngine | None = None) -> FastAPI:
    engine = engine or make_engine()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        await upgrade_database(engine)
        logger.info("Database is ready: %s", engine.url.database)
        download = asyncio.create_task(sync_daily(engine))
        yield
        download.cancel()
        with suppress(asyncio.CancelledError):
            await download
        await engine.dispose()

    app = FastAPI(title="JanFinance", lifespan=lifespan)
    app.state.engine = engine
    app.include_router(accounts.router)
    app.include_router(transactions.router)
    app.include_router(subscriptions.router)
    app.include_router(cars.router)
    app.include_router(rates.router)
    app.include_router(interest.router)
    app.include_router(goals.router)
    app.include_router(projection.router)
    app.include_router(investments.router)
    app.include_router(overview.router)
    app.include_router(history.router)

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, error: AppError) -> JSONResponse:
        level = logging.WARNING if error.status_code >= 500 else logging.INFO
        logger.log(level, "%s %s: %s", request.method, request.url.path, error.detail)
        return JSONResponse({"detail": error.detail}, error.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, error: RequestValidationError):
        # Only names of the fields, the values are personal.
        fields = ", ".join(
            f"{'.'.join(str(part) for part in item['loc'])} ({item['type']})"
            for item in error.errors()
        )
        logger.info("%s %s: invalid %s", request.method, request.url.path, fields)
        return await request_validation_exception_handler(request, error)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    # Last, so that it never hides the API.
    if STATIC_DIR.is_dir():
        app.mount("/", StaticFiles(directory=STATIC_DIR, html=True))

    return app


configure_logging()
app = create_app()
