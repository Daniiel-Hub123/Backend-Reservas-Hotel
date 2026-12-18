from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.clientes.schema import ClienteCreate, ClienteResponse, ClienteUpdate
from app.clientes.service import ClienteService

router = APIRouter(prefix="/api/v1/clientes", tags=["Clientes · BE-05"])


def get_db(request: Request):
    session_factory = request.app.state.session_factory
    if session_factory is None:
        raise RuntimeError("session_factory no está inicializada.")
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


@router.post("", response_model=ClienteResponse, status_code=status.HTTP_201_CREATED)
def crear_cliente(payload: ClienteCreate, db: Session = Depends(get_db)):
    return ClienteService(db).crear(payload)


@router.get("", response_model=list[ClienteResponse])
def listar_clientes(db: Session = Depends(get_db)):
    return ClienteService(db).listar()


@router.get("/{cliente_id}", response_model=ClienteResponse)
def obtener_cliente(cliente_id: int, db: Session = Depends(get_db)):
    return ClienteService(db).obtener(cliente_id)


@router.put("/{cliente_id}", response_model=ClienteResponse)
def actualizar_cliente(cliente_id: int, payload: ClienteUpdate, db: Session = Depends(get_db)):
    return ClienteService(db).actualizar(cliente_id, payload)