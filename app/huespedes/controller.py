from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.huespedes.schema import HuespedCreate, HuespedResponse
from app.huespedes.service import HuespedService

router = APIRouter(prefix="/api/v1/huespedes", tags=["Huéspedes · BE-06"])


def get_db(request: Request):
    session_factory = request.app.state.session_factory
    if session_factory is None:
        raise RuntimeError("session_factory no está inicializada.")
    db = session_factory()
    try:
        yield db
    finally:
        db.close()


@router.post("", response_model=HuespedResponse, status_code=status.HTTP_201_CREATED)
def registrar_huesped(payload: HuespedCreate, db: Session = Depends(get_db)):
    return HuespedService(db).registrar(payload)


@router.get("/reserva/{reserva_id}", response_model=list[HuespedResponse])
def listar_huespedes_reserva(reserva_id: int, db: Session = Depends(get_db)):
    return HuespedService(db).listar_por_reserva(reserva_id)