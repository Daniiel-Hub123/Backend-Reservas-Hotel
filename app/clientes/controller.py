from datetime import date

from fastapi import APIRouter, Depends, status

from app.clientes.model import Cliente
from app.clientes.schema import ClienteCreate, ClienteResponse, ClienteUpdate, HistorialCliente
from app.clientes.service import ClienteService
from app.configuracion.controller import ACCESO, BaseDatos, requerir_perfiles
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA
from app.reservas.schema import EstadoReserva

router = APIRouter(prefix="/api/v1/clientes", tags=["Clientes · BE-05"])
personal_clientes = Depends(requerir_perfiles(ADMINISTRADOR, RECEPCIONISTA))
personal_historial = Depends(requerir_perfiles(ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA))
RESPUESTAS = {**ACCESO, 403: {"description": "El perfil carece de permiso."}}
FICHA = {**RESPUESTAS, 404: {"description": "El cliente indicado no existe."}}
DUPLICADO = {409: {"description": "El documento está duplicado o el historial impide editarlo."}}


@router.post(
    "", response_model=ClienteResponse, status_code=status.HTTP_201_CREATED,
    dependencies=[personal_clientes], responses={**RESPUESTAS, **DUPLICADO},
)
def crear_cliente(payload: ClienteCreate, db: BaseDatos) -> Cliente:
    return ClienteService(db).crear(payload)


@router.get("", response_model=list[ClienteResponse], dependencies=[personal_clientes], responses=RESPUESTAS)
def listar_clientes(db: BaseDatos, documento: str | None = None, nombre: str | None = None) -> list[Cliente]:
    return ClienteService(db).listar(documento, nombre)


@router.get("/{cliente_id}", response_model=ClienteResponse, dependencies=[personal_clientes], responses=FICHA)
def obtener_cliente(cliente_id: int, db: BaseDatos) -> Cliente:
    return ClienteService(db).obtener(cliente_id)


@router.put(
    "/{cliente_id}", response_model=ClienteResponse,
    dependencies=[personal_clientes], responses={**FICHA, **DUPLICADO},
)
def actualizar_cliente(cliente_id: int, payload: ClienteUpdate, db: BaseDatos) -> Cliente:
    return ClienteService(db).actualizar(cliente_id, payload)


@router.get(
    "/{cliente_id}/historial", response_model=HistorialCliente,
    dependencies=[personal_historial], responses=FICHA,
)
def consultar_historial(
    cliente_id: int, db: BaseDatos, estado: EstadoReserva | None = None,
    fecha_desde: date | None = None, fecha_hasta: date | None = None,
) -> HistorialCliente:
    return ClienteService(db).historial(cliente_id, estado, fecha_desde, fecha_hasta)
