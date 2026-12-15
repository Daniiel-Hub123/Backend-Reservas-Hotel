import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.database import create_database_engine
from app.sistema.controller import create_system_router
from app.sistema.repository import DatabaseRepository
from app.sistema.service import HealthService


def create_app(database_url: str | None = None) -> FastAPI:
    engine = create_database_engine(database_url) if database_url else None

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    api = FastAPI(
        title="API de reservas de hotel",
        description="Backend del Grupo 7 para el personal de un solo hotel.",
        version="0.1.0",
        lifespan=lifespan,
    )
    api.include_router(create_system_router(HealthService(DatabaseRepository(engine))))
    return api


app = create_app(os.getenv("DATABASE_URL"))
