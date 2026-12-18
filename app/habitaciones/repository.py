from sqlalchemy import select
from sqlalchemy.orm import Session

from app.habitaciones.model import Habitacion


def listar_habitaciones(db: Session) -> list[Habitacion]:
    return list(db.scalars(select(Habitacion).order_by(Habitacion.numero)))


def buscar_habitacion(db: Session, habitacion_id: int) -> Habitacion | None:
    return db.get(Habitacion, habitacion_id)


def buscar_por_numero(db: Session, numero: str) -> Habitacion | None:
    return db.scalar(select(Habitacion).where(Habitacion.numero == numero))


def bloquear_habitacion(db: Session, habitacion_id: int) -> Habitacion | None:
    return db.get(Habitacion, habitacion_id, populate_existing=True, with_for_update=True)
