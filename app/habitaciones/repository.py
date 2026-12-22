from collections.abc import Collection

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.habitaciones.model import HABILITADA, Habitacion


def listar_habitaciones(db: Session) -> list[Habitacion]:
    return list(db.scalars(select(Habitacion).order_by(Habitacion.numero)))


def numeros_por_habitacion(db: Session, ids: Collection[int]) -> dict[int, str]:
    if not ids:
        return {}
    filas = db.execute(select(Habitacion.id, Habitacion.numero).where(Habitacion.id.in_(ids)))
    return {habitacion_id: numero for habitacion_id, numero in filas}


def listar_habitaciones_habilitadas(
    db: Session,
    *,
    tipo: str | None = None,
    capacidad_minima: int | None = None,
    excluir_ids: Collection[int] = (),
) -> list[Habitacion]:
    consulta = select(Habitacion).where(Habitacion.estado_operativo == HABILITADA)
    if tipo is not None:
        tipo_limpio = tipo.strip()
        if tipo_limpio:
            consulta = consulta.where(func.lower(Habitacion.tipo) == tipo_limpio.lower())
    if capacidad_minima is not None:
        consulta = consulta.where(Habitacion.capacidad_maxima >= capacidad_minima)
    if excluir_ids:
        consulta = consulta.where(Habitacion.id.not_in(excluir_ids))
    return list(db.scalars(consulta.order_by(Habitacion.numero)))


def buscar_habitacion(db: Session, habitacion_id: int) -> Habitacion | None:
    return db.get(Habitacion, habitacion_id)


def buscar_por_numero(db: Session, numero: str) -> Habitacion | None:
    return db.scalar(select(Habitacion).where(Habitacion.numero == numero))


def bloquear_habitacion(db: Session, habitacion_id: int) -> Habitacion | None:
    return db.get(Habitacion, habitacion_id, populate_existing=True, with_for_update=True)
