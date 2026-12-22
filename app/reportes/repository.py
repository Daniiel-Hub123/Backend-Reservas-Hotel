from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.configuracion.model import CuentaContable, Usuario
from app.habitaciones.model import EstadoHabitacionHistorico, Habitacion
from app.huespedes.model import HuespedReserva
from app.movimientos.model import Movimiento
from app.reservas.model import EN_CURSO, FINALIZADA, Reserva

ESTADOS_ESTADIA = (EN_CURSO, FINALIZADA)


def movimientos_del_periodo(db: Session, fecha_inicio: date, fecha_fin: date) -> list[tuple]:
    """Devuelve (movimiento, cuenta, usuario, tipo del movimiento original) en orden cronológico."""
    original = aliased(Movimiento)
    consulta = (
        select(Movimiento, CuentaContable, Usuario, original.tipo)
        .join(CuentaContable, CuentaContable.id == Movimiento.cuenta_id)
        .join(Usuario, Usuario.id == Movimiento.usuario_id)
        .outerjoin(original, original.id == Movimiento.movimiento_original_id)
        .where(Movimiento.fecha >= fecha_inicio, Movimiento.fecha <= fecha_fin)
        .order_by(Movimiento.fecha, Movimiento.registrado_en, Movimiento.id)
    )
    return [tuple(fila) for fila in db.execute(consulta)]


def huespedes_alojados(
    db: Session, fecha_inicio: date | None, fecha_fin: date | None, habitacion_id: int | None
) -> list[tuple]:
    """Devuelve (huésped, reserva, habitación) de estadías en curso o finalizadas, de la más reciente a la más antigua."""
    entrada = func.coalesce(Reserva.fecha_check_in, Reserva.fecha_entrada)
    salida = func.coalesce(Reserva.fecha_check_out, Reserva.fecha_salida)
    consulta = (
        select(HuespedReserva, Reserva, Habitacion)
        .join(Reserva, Reserva.id == HuespedReserva.reserva_id)
        .join(Habitacion, Habitacion.id == Reserva.habitacion_id)
        .where(Reserva.estado.in_(ESTADOS_ESTADIA))
        .order_by(entrada.desc(), Reserva.id.desc(), HuespedReserva.id)
    )
    if fecha_inicio is not None:
        consulta = consulta.where(salida >= fecha_inicio)
    if fecha_fin is not None:
        consulta = consulta.where(entrada <= fecha_fin)
    if habitacion_id is not None:
        consulta = consulta.where(Reserva.habitacion_id == habitacion_id)
    return [tuple(fila) for fila in db.execute(consulta)]


def historial_habitaciones_hasta(db: Session, fecha_fin: date) -> list[tuple[EstadoHabitacionHistorico, str]]:
    consulta = (
        select(EstadoHabitacionHistorico, Habitacion.tipo)
        .join(Habitacion, Habitacion.id == EstadoHabitacionHistorico.habitacion_id)
        .where((EstadoHabitacionHistorico.desde <= fecha_fin) | EstadoHabitacionHistorico.desde.is_(None))
        .order_by(EstadoHabitacionHistorico.habitacion_id, EstadoHabitacionHistorico.desde.asc().nulls_first(),
                  EstadoHabitacionHistorico.id)
    )
    return [tuple(fila) for fila in db.execute(consulta)]


def estadias_que_tocan(db: Session, fecha_inicio: date, fecha_fin: date, habitacion_ids: set[int]) -> list[Reserva]:
    """Estadías en curso o finalizadas con alguna noche entre ``fecha_inicio`` y ``fecha_fin`` (inclusive)."""
    consulta = select(Reserva).where(
        Reserva.estado.in_(ESTADOS_ESTADIA),
        Reserva.habitacion_id.in_(habitacion_ids),
        func.coalesce(Reserva.fecha_check_in, Reserva.fecha_entrada) <= fecha_fin,
        func.coalesce(Reserva.fecha_check_out, Reserva.fecha_salida) > fecha_inicio,
    )
    return list(db.scalars(consulta))
