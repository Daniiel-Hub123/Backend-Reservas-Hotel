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
from app.habitaciones.controller import router as habitaciones_router
from app.habitaciones.service import DatosInvalidos
from app.reservas.controller import router as reservas_router
from app.clientes.controller import router as clientes_router
from app.huespedes.controller import router as huespedes_router
from app.facturacion.controller import router as facturacion_router
from app.movimientos.controller import router as movimientos_router
from app.reportes.controller import router as reportes_router
from app.sistema.controller import create_system_router
from app.sistema.repository import DatabaseRepository
from app.sistema.service import HealthService


def mensaje_validacion(tipo: str, campo: object, contexto: dict, ruta: str = "") -> str:
    if campo == "motivo" and tipo in ("missing", "string_too_short"):
        if ruta.endswith("/cancelar"):
            return "Indica el motivo de la cancelación."
        return "Indica un motivo."
    if tipo == "missing":
        return "Completa este campo."
    if tipo == "string_too_short" or (tipo == "too_short" and campo == "contrasena"):
        return f"Escribe al menos {contexto['min_length']} caracteres."
    if tipo == "string_too_long" or (tipo == "too_long" and campo == "contrasena"):
        return f"Escribe como máximo {contexto['max_length']} caracteres."
    if campo in ("hora_entrada", "hora_salida"):
        return "Usa el formato HH:MM de 24 horas, por ejemplo 14:00."
    if campo == "impuesto":
        return "Escribe un porcentaje entre 0 y 100 con hasta dos decimales."
    if tipo == "literal_error" and campo == "clasificacion":
        return "Elige activo, pasivo, patrimonio, ingreso o gasto."
    if tipo == "literal_error" and campo == "forma_pago":
        return "Elige efectivo, tarjeta o transferencia."
    if tipo == "literal_error" and campo == "estado_operativo":
        return "Elige habilitada, mantenimiento o fuera_de_servicio."
    if tipo == "literal_error" and campo == "estado":
        return "Elige confirmada, en_curso, finalizada o cancelada."
    if campo in ("capacidad_maxima", "capacidad_minima", "cliente_titular_id", "habitacion_id", "cantidad"):
        return "Escribe un número entero mayor que 0."
    if campo in ("fecha_entrada", "fecha_salida", "fecha_desde", "fecha_hasta", "fecha_inicio", "fecha_fin", "fecha"):
        return "Usa una fecha válida en formato AAAA-MM-DD."
    if campo == "importe":
        return "Escribe un importe mayor que 0.00 con hasta dos decimales."
    if campo == "precio_unitario":
        return "Escribe un precio mayor o igual a 0.00 con hasta dos decimales."
    if tipo == "literal_error" and campo == "tipo":
        return "Elige ingreso, gasto o reverso."
    if tipo == "literal_error" and campo == "detalle":
        return "Elige diario o tipo."
    if campo == "cuenta_id":
        return "Escribe un número entero mayor que 0."
    if campo == "tarifa_noche":
        return "Escribe una tarifa mayor que 0.00 con hasta dos decimales."
    return {
        "bool_parsing": "Usa true o false.",
        "extra_forbidden": "Quita este campo de la solicitud.",
        "string_type": "Escribe un texto.",
        "texto_con_nulo": "Quita los caracteres nulos del texto.",
        "texto_vacio": "Escribe un texto que no esté vacío.",
        "zona_horaria_invalida": "Usa una zona horaria como America/Guayaquil.",
    }.get(tipo, "Revisa el valor de este campo.")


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
    api.include_router(habitaciones_router)
    api.include_router(reservas_router)
    api.include_router(clientes_router)
    api.include_router(huespedes_router)
    api.include_router(facturacion_router)
    api.include_router(movimientos_router)
    api.include_router(reportes_router)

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

    @api.exception_handler(DatosInvalidos)
    async def datos_invalidos(_: Request, error: DatosInvalidos) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(error)})

    @api.exception_handler(RequestValidationError)
    async def solicitud_invalida(solicitud: Request, error: RequestValidationError) -> JSONResponse:
        # El input original puede contener una contraseña.
        detalles = [
            {
                "loc": dato["loc"],
                "type": dato["type"],
                "msg": mensaje_validacion(
                    dato["type"], dato["loc"][-1] if dato["loc"] else None,
                    dato.get("ctx", {}), solicitud.url.path,
                ),
            }
            for dato in error.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": detalles})

    @api.exception_handler(OperationalError)
    async def base_no_disponible(_: Request, error: OperationalError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "PostgreSQL no está disponible."})

    return api


app = create_app()
