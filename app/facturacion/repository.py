from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facturacion.model import Factura, NumeracionFactura, Pago
from app.reservas.model import Reserva


def bloquear_reserva(db: Session, reserva_id: int) -> Reserva | None:
    return db.scalar(select(Reserva).where(Reserva.id == reserva_id).with_for_update())


def bloquear_factura(db: Session, factura_id: int) -> Factura | None:
    return db.scalar(select(Factura).where(Factura.id == factura_id).with_for_update())


def factura_vigente(db: Session, reserva_id: int) -> Factura | None:
    return db.scalar(select(Factura).where(Factura.reserva_id == reserva_id, Factura.estado == "emitida"))


def siguiente_numero(db: Session) -> str:
    numeracion = db.get(NumeracionFactura, 1, with_for_update=True)
    numeracion.ultimo += 1
    return f"FAC-{numeracion.ultimo:06d}"


def listar(db: Session) -> list[Factura]:
    return list(db.scalars(select(Factura).order_by(Factura.id.desc())))


def pagos_factura(db: Session, factura_id: int) -> list[Pago]:
    return list(db.scalars(select(Pago).where(Pago.factura_id == factura_id).order_by(Pago.id)))


def buscar_referencia(db: Session, forma: str, referencia: str) -> int | None:
    return db.scalar(select(Pago.id).where(Pago.forma_pago == forma, Pago.referencia == referencia))


def estados_por_reserva(db: Session, ids: Sequence[int]) -> dict[int, str]:
    if not ids:
        return {}
    filas = db.execute(select(Factura.reserva_id, Factura.estado).where(
        Factura.reserva_id.in_(ids),
    ).order_by(Factura.id))
    return {reserva_id: estado for reserva_id, estado in filas}
