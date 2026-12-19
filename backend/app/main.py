from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import Engine

from . import (
    accounts,
    cars,
    goals,
    overview,
    projection,
    rates,
    savings,
    subscriptions,
    transactions,
)
from .db import Base, make_engine


def create_app(engine: Engine | None = None) -> FastAPI:
    engine = engine or make_engine()

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        Base.metadata.create_all(engine)
        yield
        engine.dispose()

    app = FastAPI(title="JanFinance", lifespan=lifespan)
    app.state.engine = engine
    app.include_router(accounts.router)
    app.include_router(transactions.router)
    app.include_router(subscriptions.router)
    app.include_router(cars.router)
    app.include_router(rates.router)
    app.include_router(savings.router)
    app.include_router(goals.router)
    app.include_router(projection.router)
    app.include_router(overview.router)
    return app


app = create_app()
