from fastapi import APIRouter, Depends, status

from app.configuracion.controller import ACCESO, BaseDatos, requerir_perfiles
from app.configuracion.model import ADMINISTRADOR, RECEPCIONISTA
from app.huespedes.model import HuespedReserva
from app.huespedes.schema import HuespedCreate, HuespedResponse
from app.huespedes.service import HuespedService

router = APIRouter(prefix="/api/v1/huespedes", tags=["Huéspedes · BE-06"])


@router.post(
    "", response_model=HuespedResponse, status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(requerir_perfiles(RECEPCIONISTA))],
    responses={
        **ACCESO,
        403: {"description": "El perfil carece de permiso de recepción."},
        404: {"description": "La reserva o el cliente indicado no existe."},
        409: {"description": "La capacidad, el titular o el estado impiden el registro."},
    },
)
def registrar_huesped(payload: HuespedCreate, db: BaseDatos) -> HuespedReserva:
    return HuespedService(db).registrar(payload)


@router.get(
    "/reserva/{reserva_id}", response_model=list[HuespedResponse],
    dependencies=[Depends(requerir_perfiles(ADMINISTRADOR, RECEPCIONISTA))],
    responses={**ACCESO, 403: {"description": "El perfil carece de permiso."},
               404: {"description": "La reserva indicada no existe."}},
)
def listar_huespedes_reserva(reserva_id: int, db: BaseDatos) -> list[HuespedReserva]:
    return HuespedService(db).listar_por_reserva(reserva_id)
