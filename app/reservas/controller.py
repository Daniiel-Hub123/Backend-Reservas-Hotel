from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.configuracion.controller import ACCESO, BaseDatos, requerir_perfiles, usuario_actual
from app.configuracion.model import RECEPCIONISTA, Usuario
from app.reservas import service
from app.reservas.model import Reserva
from app.reservas.schema import DatosReserva, EstadoReserva, ReservaPublica

router = APIRouter(prefix="/api/v1/reservas", tags=["Reservas"])

CONSULTA_RESERVA = {
    **ACCESO,
    404: {"description": "La reserva indicada no existe."},
}
CREACION_RESERVA = {
    **ACCESO,
    403: {"description": "El perfil carece de permiso de recepción."},
    404: {"description": "El cliente titular o la habitación indicada no existe."},
    409: {"description": "La habitación no está habilitada o ya tiene una reserva en esas fechas."},
    422: {"description": "Los datos o fechas de la reserva son inválidos."},
}

recepcionista_actual = Annotated[Usuario, Depends(requerir_perfiles(RECEPCIONISTA))]


@router.get(
    "",
    response_model=list[ReservaPublica],
    summary="Listar reservas registradas",
    dependencies=[Depends(usuario_actual)],
    responses={**ACCESO, 422: {"description": "Los filtros de búsqueda son inválidos."}},
)
def listar_reservas(
    db: BaseDatos,
    cliente_titular_id: Annotated[int | None, Query(gt=0, description="Filtrar por cliente titular.")] = None,
    habitacion_id: Annotated[int | None, Query(gt=0, description="Filtrar por habitación.")] = None,
    estado: Annotated[EstadoReserva | None, Query(description="Filtrar por estado de la reserva.")] = None,
    fecha_desde: Annotated[date | None, Query(description="Fecha inicial del filtro en formato AAAA-MM-DD.")] = None,
    fecha_hasta: Annotated[date | None, Query(description="Fecha final del filtro en formato AAAA-MM-DD.")] = None,
) -> list[Reserva]:
    return service.listar_reservas(
        db,
        cliente_titular_id=cliente_titular_id,
        habitacion_id=habitacion_id,
        estado=estado,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )


@router.post(
    "",
    response_model=ReservaPublica,
    status_code=201,
    summary="Crear una reserva de habitación",
    responses=CREACION_RESERVA,
)
def crear_reserva(datos: DatosReserva, db: BaseDatos, usuario: recepcionista_actual) -> Reserva:
    return service.crear_reserva(db, datos, usuario)


@router.get(
    "/{reserva_id}",
    response_model=ReservaPublica,
    summary="Consultar una reserva por identificador",
    dependencies=[Depends(usuario_actual)],
    responses=CONSULTA_RESERVA,
)
def consultar_reserva(reserva_id: int, db: BaseDatos) -> Reserva:
    return service.consultar_reserva(db, reserva_id)
