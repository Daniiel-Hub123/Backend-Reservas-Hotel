from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import sessionmaker

from app.configuracion.controller import router as configuracion_router
from app.configuracion.service import AccesoNoAutorizado, Conflicto, RecursoInexistente
from app.database import create_database_engine, get_database_url
from app.sistema.controller import create_system_router
from app.sistema.repository import DatabaseRepository
from app.sistema.service import HealthService


def create_app(database_url: str | None = None) -> FastAPI:
    url = database_url or get_database_url()
    engine = create_database_engine(url) if url else None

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
    api.state.session_factory = sessionmaker(engine, expire_on_commit=False) if engine else None
    api.include_router(create_system_router(HealthService(DatabaseRepository(engine))))
    api.include_router(configuracion_router)

    @api.exception_handler(AccesoNoAutorizado)
    async def acceso_no_autorizado(_: Request, error: AccesoNoAutorizado) -> JSONResponse:
        return JSONResponse(
            status_code=401, content={"detail": "Acceso no autorizado."},
            headers={"WWW-Authenticate": "Bearer"},
        )

    @api.exception_handler(RecursoInexistente)
    async def recurso_inexistente(_: Request, error: RecursoInexistente) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @api.exception_handler(Conflicto)
    async def conflicto(_: Request, error: Conflicto) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(error)})

    @api.exception_handler(RequestValidationError)
    async def solicitud_invalida(_: Request, error: RequestValidationError) -> JSONResponse:
        # El input original puede contener una contraseña.
        detalles = [
            {"loc": dato["loc"], "type": dato["type"], "msg": "Revisa el valor de este campo."}
            for dato in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detalles})

    @api.exception_handler(OperationalError)
    async def base_no_disponible(_: Request, error: OperationalError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "PostgreSQL no está disponible."})

    return api


app = create_app()
