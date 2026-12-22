from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.configuracion.controller import BaseDatos, requerir_perfiles
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, Usuario
from app.reportes import service
from app.reportes.schema import LibroDiario, RegistroHuespedes, ReporteOcupacion

router = APIRouter(prefix="/api/v1/reportes", tags=["Reportes"])

ACCESO = {
    401: {"description": "Sesión inválida o expirada."},
    403: {"description": "El perfil no tiene permiso para este reporte."},
}
RANGO_INVALIDO = {422: {"description": "La fecha de inicio es posterior a la de cierre o el formato es inválido."}}

contable = Annotated[Usuario, Depends(requerir_perfiles(CONTABILIDAD, ADMINISTRADOR))]
recepcion = Annotated[Usuario, Depends(requerir_perfiles(RECEPCIONISTA, ADMINISTRADOR))]
administrador = Annotated[Usuario, Depends(requerir_perfiles(ADMINISTRADOR))]

FechaInicio = Annotated[date, Query(description="Fecha de inicio, AAAA-MM-DD.")]
FechaFin = Annotated[date, Query(description="Fecha de cierre, AAAA-MM-DD.")]


@router.get(
    "/libro-diario", response_model=LibroDiario, summary="Generar el libro diario",
    responses={**ACCESO, **RANGO_INVALIDO},
)
def libro_diario(db: BaseDatos, _: contable, fecha_inicio: FechaInicio, fecha_fin: FechaFin) -> LibroDiario:
    return service.libro_diario(db, fecha_inicio, fecha_fin)


@router.get(
    "/huespedes", response_model=RegistroHuespedes, summary="Generar el registro de huéspedes",
    responses={**ACCESO, **RANGO_INVALIDO, 404: {"description": "La habitación indicada no existe."}},
)
def registro_huespedes(
    db: BaseDatos,
    _: recepcion,
    fecha_inicio: Annotated[date | None, Query(description="Inicio del rango de estadía, AAAA-MM-DD.")] = None,
    fecha_fin: Annotated[date | None, Query(description="Fin del rango de estadía, AAAA-MM-DD.")] = None,
    numero_habitacion: Annotated[str | None, Query(min_length=1, max_length=20, description="Número de habitación.")] = None,
) -> RegistroHuespedes:
    return service.registro_huespedes(db, fecha_inicio, fecha_fin, numero_habitacion)


@router.get(
    "/ocupacion", response_model=ReporteOcupacion, summary="Generar el registro de ocupación",
    responses={
        **ACCESO, **RANGO_INVALIDO,
        409: {"description": "No hay habitaciones habilitadas: la configuración está incompleta."},
    },
)
def reporte_ocupacion(
    db: BaseDatos,
    _: administrador,
    fecha_inicio: FechaInicio,
    fecha_fin: FechaFin,
    detalle: Annotated[Literal["diario", "tipo"], Query(description="Detalle diario o por tipo de habitación.")] = "diario",
) -> ReporteOcupacion:
    return service.reporte_ocupacion(db, fecha_inicio, fecha_fin, detalle)
