from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.movimientos.model import INGRESO, Movimiento


def buscar(db: Session, movimiento_id: int) -> Movimiento | None:
    return db.get(Movimiento, movimiento_id)


def bloquear(db: Session, movimiento_id: int) -> Movimiento | None:
    return db.scalar(select(Movimiento).where(Movimiento.id == movimiento_id).with_for_update())


def ingreso_de_pago(db: Session, pago_id: int, *, bloquear: bool = False) -> Movimiento | None:
    consulta = select(Movimiento).where(Movimiento.pago_id == pago_id, Movimiento.tipo == INGRESO)
    return db.scalar(consulta.with_for_update() if bloquear else consulta)


def reverso_de(db: Session, movimiento_id: int) -> Movimiento | None:
    return db.scalar(select(Movimiento).where(Movimiento.movimiento_original_id == movimiento_id))


def buscar_gasto(db: Session, proveedor: str, comprobante: str) -> Movimiento | None:
    return db.scalar(
        select(Movimiento).where(Movimiento.proveedor == proveedor, Movimiento.comprobante == comprobante)
    )


def listar(
    db: Session,
    *,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    tipo: str | None = None,
    cuenta_id: int | None = None,
) -> list[Movimiento]:
    consulta = select(Movimiento)
    if fecha_desde is not None:
        consulta = consulta.where(Movimiento.fecha >= fecha_desde)
    if fecha_hasta is not None:
        consulta = consulta.where(Movimiento.fecha <= fecha_hasta)
    if tipo is not None:
        consulta = consulta.where(Movimiento.tipo == tipo)
    if cuenta_id is not None:
        consulta = consulta.where(Movimiento.cuenta_id == cuenta_id)
    return list(db.scalars(consulta.order_by(Movimiento.fecha, Movimiento.id)))
