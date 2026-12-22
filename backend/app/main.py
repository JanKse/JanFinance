import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncEngine
from starlette.middleware.trustedhost import TrustedHostMiddleware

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

# The app has no login. Any website could point its own domain to this computer and read the data,
# but the browser then sends that domain here.
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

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

    # The documentation runs a script from another server, so it is only for development.
    docs = None if STATIC_DIR.is_dir() else "/docs"
    app = FastAPI(title="JanFinance", lifespan=lifespan, docs_url=docs, redoc_url=None)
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

    @app.middleware("http")
    async def reject_other_sites(request: Request, call_next) -> Response:
        """Other websites cannot read the responses, but could still start a download."""
        site = request.headers.get("sec-fetch-site", "none")
        if request.method not in ("GET", "HEAD") and site not in ("same-origin", "none"):
            return JSONResponse({"detail": "Požiadavka prišla z inej stránky."}, 403)
        return await call_next(request)

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request: Request, _error: IntegrityError) -> JSONResponse:
        # The usual cases are checked before, this one was changed by a parallel request.
        logger.warning("%s %s: conflict in the database", request.method, request.url.path)
        return JSONResponse({"detail": "Údaje sa medzitým zmenili, obnov stránku."}, 409)

    @app.exception_handler(OverflowError)
    async def overflow_error_handler(request: Request, _error: OverflowError) -> JSONResponse:
        logger.info("%s %s: number out of range", request.method, request.url.path)
        return JSONResponse({"detail": "Číslo je príliš veľké."}, 422)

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
