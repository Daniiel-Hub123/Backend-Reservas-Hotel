from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.configuracion.controller import ACCESO, ADMIN, BaseDatos, solo_administrador, usuario_actual
from app.habitaciones import service
from app.habitaciones.model import Habitacion
from app.habitaciones.schema import (
    CambioEstadoHabitacion,
    DatosHabitacion,
    DisponibilidadRespuesta,
    HabitacionPublica,
)

router = APIRouter(prefix="/api/v1/habitaciones", tags=["Habitaciones"])

CONSULTA_HABITACION = {
    **ACCESO,
    404: {"description": "La habitación indicada no existe."},
}
CONSULTA_DISPONIBILIDAD = {
    **ACCESO,
    404: {"description": "Los parámetros del hotel aún no están configurados."},
    422: {"description": "Las fechas o filtros de consulta son inválidos."},
}
CAMBIO_HABITACION = {
    **ADMIN,
    404: {"description": "La habitación indicada no existe."},
    409: {"description": "Los datos entran en conflicto con el catálogo o las reservas vigentes."},
}


@router.get(
    "",
    response_model=list[HabitacionPublica],
    summary="Listar habitaciones registradas",
    dependencies=[Depends(usuario_actual)],
    responses=ACCESO,
)
def listar_habitaciones(db: BaseDatos) -> list[Habitacion]:
    return service.listar_habitaciones(db)


@router.get(
    "/disponibilidad",
    response_model=DisponibilidadRespuesta,
    summary="Consultar habitaciones disponibles por rango de fechas",
    dependencies=[Depends(usuario_actual)],
    responses=CONSULTA_DISPONIBILIDAD,
)
def consultar_disponibilidad(
    db: BaseDatos,
    fecha_entrada: Annotated[date, Query(description="Fecha de entrada en formato AAAA-MM-DD.")],
    fecha_salida: Annotated[date, Query(description="Fecha de salida posterior a la entrada en formato AAAA-MM-DD.")],
    tipo: Annotated[str | None, Query(max_length=50, description="Filtro opcional por tipo de habitación.")] = None,
    capacidad_minima: Annotated[
        int | None, Query(gt=0, description="Filtro opcional por capacidad mínima de huéspedes.")
    ] = None,
) -> DisponibilidadRespuesta:
    return service.consultar_disponibilidad(
        db,
        fecha_entrada=fecha_entrada,
        fecha_salida=fecha_salida,
        tipo=tipo,
        capacidad_minima=capacidad_minima,
    )


@router.post(
    "",
    response_model=HabitacionPublica,
    status_code=201,
    summary="Registrar una nueva habitación",
    dependencies=[solo_administrador],
    responses=CAMBIO_HABITACION,
)
def registrar_habitacion(datos: DatosHabitacion, db: BaseDatos) -> Habitacion:
    return service.registrar_habitacion(db, datos)


@router.get(
    "/{habitacion_id}",
    response_model=HabitacionPublica,
    summary="Consultar una habitación por identificador",
    dependencies=[Depends(usuario_actual)],
    responses=CONSULTA_HABITACION,
)
def consultar_habitacion(habitacion_id: int, db: BaseDatos) -> Habitacion:
    return service.consultar_habitacion(db, habitacion_id)


@router.patch(
    "/{habitacion_id}/estado",
    response_model=HabitacionPublica,
    summary="Actualizar el estado operativo de una habitación",
    dependencies=[solo_administrador],
    responses=CAMBIO_HABITACION,
)
def cambiar_estado(habitacion_id: int, datos: CambioEstadoHabitacion, db: BaseDatos) -> Habitacion:
    return service.cambiar_estado_habitacion(db, habitacion_id, datos.estado_operativo)
