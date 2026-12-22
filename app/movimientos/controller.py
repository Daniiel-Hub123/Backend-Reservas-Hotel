from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.configuracion.controller import BaseDatos, requerir_perfiles
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, Usuario
from app.movimientos import service
from app.movimientos.model import Movimiento
from app.movimientos.schema import GastoNuevo, MovimientoPublico, ReversoNuevo

router = APIRouter(prefix="/api/v1/movimientos", tags=["Movimientos"])
consulta_contable = Annotated[Usuario, Depends(requerir_perfiles(CONTABILIDAD, ADMINISTRADOR))]
contable = Annotated[Usuario, Depends(requerir_perfiles(CONTABILIDAD))]

ACCESO = {
    401: {"description": "Sesión inválida o expirada."},
    403: {"description": "El perfil no tiene permiso contable."},
}
CONSULTA = {**ACCESO, 404: {"description": "El movimiento no existe."}}
REGISTRO_GASTO = {
    **ACCESO,
    404: {"description": "La cuenta contable o los parámetros del hotel no existen."},
    409: {"description": "La cuenta no es de gasto o está inactiva, o el comprobante ya está registrado."},
    422: {"description": "La fecha es futura o algún dato es inválido."},
}
REVERSO = {
    **ACCESO,
    404: {"description": "El movimiento no existe."},
    409: {"description": "El movimiento es un ingreso, ya es un reverso o ya fue reversado."},
    422: {"description": "El motivo es obligatorio."},
}


@router.get(
    "", response_model=list[MovimientoPublico], summary="Consultar movimientos económicos",
    responses={**ACCESO, 422: {"description": "El rango de fechas es inválido."}},
)
def listar(
    db: BaseDatos,
    _: consulta_contable,
    fecha_desde: Annotated[date | None, Query(description="Fecha inicial, AAAA-MM-DD.")] = None,
    fecha_hasta: Annotated[date | None, Query(description="Fecha final, AAAA-MM-DD.")] = None,
    tipo: Annotated[Literal["ingreso", "gasto", "reverso"] | None, Query(description="Tipo de movimiento.")] = None,
    cuenta_id: Annotated[int | None, Query(gt=0, description="Cuenta contable.")] = None,
) -> list[Movimiento]:
    return service.listar_movimientos(
        db, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta, tipo=tipo, cuenta_id=cuenta_id
    )


@router.post(
    "/gastos", response_model=MovimientoPublico, status_code=201,
    summary="Registrar un gasto operativo", responses=REGISTRO_GASTO,
)
def registrar_gasto(datos: GastoNuevo, db: BaseDatos, usuario: contable) -> Movimiento:
    return service.registrar_gasto(db, datos, usuario)


@router.get(
    "/{movimiento_id}", response_model=MovimientoPublico,
    summary="Consultar un movimiento", responses=CONSULTA,
)
def consultar(movimiento_id: int, db: BaseDatos, _: consulta_contable) -> Movimiento:
    return service.consultar_movimiento(db, movimiento_id)


@router.post(
    "/{movimiento_id}/reverso", response_model=MovimientoPublico, status_code=201,
    summary="Reversar un gasto", responses=REVERSO,
)
def reversar(movimiento_id: int, datos: ReversoNuevo, db: BaseDatos, usuario: contable) -> Movimiento:
    return service.reversar_movimiento(db, movimiento_id, datos.motivo, usuario)
