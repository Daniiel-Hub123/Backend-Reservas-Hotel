from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.facturacion.model import Factura, Pago
from app.reservas.model import Reserva


def bloquear_reserva(db: Session, reserva_id: int) -> Reserva | None:
    return db.scalar(select(Reserva).where(Reserva.id == reserva_id).with_for_update())


def bloquear_factura(db: Session, factura_id: int) -> Factura | None:
    return db.scalar(select(Factura).where(Factura.id == factura_id).with_for_update())


def factura_vigente(db: Session, reserva_id: int) -> Factura | None:
    return db.scalar(select(Factura).where(Factura.reserva_id == reserva_id, Factura.estado == "emitida"))


def siguiente_numero(db: Session) -> str:
    numero = db.scalar(text("SELECT nextval('factura_numero_seq')"))
    return f"FAC-{numero:06d}"


def listar(db: Session) -> list[Factura]:
    return list(db.scalars(select(Factura).order_by(Factura.id.desc())))


def pagos_factura(db: Session, factura_id: int) -> list[Pago]:
    return list(db.scalars(select(Pago).where(Pago.factura_id == factura_id).order_by(Pago.id)))


def referencia_usada(db: Session, forma: str, referencia: str) -> bool:
    return db.scalar(select(Pago.id).where(Pago.forma_pago == forma, Pago.referencia == referencia)) is not None
