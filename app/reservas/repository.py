from datetime import date

from sqlalchemy import and_, or_, select, text
from sqlalchemy.orm import Session

from app.reservas.model import CONFIRMADA, EN_CURSO, ESTADOS_VIGENTES, Reserva


def siguiente_codigo_reserva(db: Session) -> str:
    secuencia = db.execute(text("SELECT nextval('reserva_codigo_seq')")).scalar_one()
    return f"RES-{secuencia:04d}"


def buscar_reserva(db: Session, reserva_id: int) -> Reserva | None:
    return db.get(Reserva, reserva_id)


def bloquear_reserva(db: Session, reserva_id: int) -> Reserva | None:
    return db.get(Reserva, reserva_id, populate_existing=True, with_for_update=True)


def listar_reservas(
    db: Session,
    *,
    cliente_titular_id: int | None = None,
    habitacion_id: int | None = None,
    estado: str | None = None,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
) -> list[Reserva]:
    consulta = select(Reserva)
    if cliente_titular_id is not None:
        consulta = consulta.where(Reserva.cliente_titular_id == cliente_titular_id)
    if habitacion_id is not None:
        consulta = consulta.where(Reserva.habitacion_id == habitacion_id)
    if estado is not None:
        consulta = consulta.where(Reserva.estado == estado)
    if fecha_desde is not None:
        consulta = consulta.where(Reserva.fecha_salida > fecha_desde)
    if fecha_hasta is not None:
        consulta = consulta.where(Reserva.fecha_entrada <= fecha_hasta)
    return list(db.scalars(consulta.order_by(Reserva.fecha_registro.desc(), Reserva.id.desc())))


def buscar_solapamiento_vigente(
    db: Session,
    habitacion_id: int,
    fecha_entrada: date,
    fecha_salida: date,
) -> Reserva | None:
    consulta = (
        select(Reserva)
        .where(
            Reserva.habitacion_id == habitacion_id,
            Reserva.estado.in_(ESTADOS_VIGENTES),
            Reserva.fecha_entrada < fecha_salida,
            Reserva.fecha_salida > fecha_entrada,
        )
        .order_by(Reserva.fecha_entrada, Reserva.id)
        .limit(1)
    )
    return db.scalar(consulta)


def listar_habitaciones_ocupadas_en_rango(
    db: Session,
    fecha_entrada: date,
    fecha_salida: date,
) -> set[int]:
    consulta = (
        select(Reserva.habitacion_id)
        .where(
            Reserva.estado.in_(ESTADOS_VIGENTES),
            Reserva.fecha_entrada < fecha_salida,
            Reserva.fecha_salida > fecha_entrada,
        )
        .distinct()
    )
    return set(db.scalars(consulta))


def listar_codigos_reservas_vigentes_desde(
    db: Session,
    habitacion_id: int,
    desde_fecha: date,
) -> list[str]:
    consulta = (
        select(Reserva.codigo_reserva)
        .where(
            Reserva.habitacion_id == habitacion_id,
            or_(
                Reserva.estado == EN_CURSO,
                and_(Reserva.estado == CONFIRMADA, Reserva.fecha_salida > desde_fecha),
            ),
        )
        .order_by(Reserva.fecha_entrada, Reserva.codigo_reserva)
    )
    return list(db.scalars(consulta))
