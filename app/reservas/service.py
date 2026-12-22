from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.orm import Session

from app.clientes.model import Cliente
from app.configuracion.model import Usuario
from app.configuracion.service import Conflicto, RecursoInexistente
from app.habitaciones import repository as habitaciones_repository
from app.habitaciones import service as habitaciones_service
from app.habitaciones.service import DatosInvalidos
from app.huespedes.repository import HuespedRepository
from app.reservas import repository
from app.reservas.model import CANCELADA, CONFIRMADA, EN_CURSO, FINALIZADA, Reserva
from app.reservas.schema import DatosReserva


def verificar_cliente_existe(db: Session, cliente_titular_id: int) -> bool:
    return db.get(Cliente, cliente_titular_id, with_for_update=True) is not None


def tiene_factura_vigente(db: Session, reserva_id: int) -> bool:
    from app.facturacion.repository import factura_vigente
    return factura_vigente(db, reserva_id) is not None


def contar_huespedes_reserva(db: Session, reserva_id: int) -> int:
    return HuespedRepository(db).contar_por_reserva(reserva_id)


def listar_reservas(
    db: Session,
    *,
    cliente_titular_id: int | None = None,
    habitacion_id: int | None = None,
    estado: str | None = None,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
) -> list[Reserva]:
    if fecha_desde is not None and fecha_hasta is not None and fecha_hasta < fecha_desde:
        raise DatosInvalidos("La fecha final no puede ser anterior a la fecha inicial.")
    return repository.listar_reservas(
        db,
        cliente_titular_id=cliente_titular_id,
        habitacion_id=habitacion_id,
        estado=estado,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
    )


def consultar_reserva(db: Session, reserva_id: int) -> Reserva:
    reserva = repository.buscar_reserva(db, reserva_id)
    if reserva is None:
        raise RecursoInexistente("La reserva indicada no existe.")
    return reserva


def crear_reserva(db: Session, datos: DatosReserva, usuario: Usuario) -> Reserva:
    if not verificar_cliente_existe(db, datos.cliente_titular_id):
        raise RecursoInexistente("El cliente titular indicado no existe.")

    hoy = habitaciones_service.fecha_actual_hotel(db)
    if datos.fecha_entrada < hoy:
        raise DatosInvalidos("La fecha de entrada no puede ser anterior a la fecha actual.")
    if datos.fecha_salida <= datos.fecha_entrada:
        raise DatosInvalidos("La fecha de salida debe ser posterior a la fecha de entrada.")

    # Bloquea la habitación antes de verificar disponibilidad y guardar en la misma transacción.
    habitacion = habitaciones_repository.bloquear_habitacion(db, datos.habitacion_id)
    if habitacion is None:
        raise RecursoInexistente("La habitación indicada no existe.")
    if not habitacion.es_reservable():
        raise Conflicto(f"La habitación {habitacion.numero} no está habilitada para reservas.")

    conflicto = repository.buscar_solapamiento_vigente(
        db,
        habitacion.id,
        datos.fecha_entrada,
        datos.fecha_salida,
    )
    if conflicto is not None:
        raise Conflicto(
            f"La habitación {habitacion.numero} ya tiene una reserva vigente en las fechas seleccionadas "
            f"({conflicto.codigo_reserva})."
        )

    noches = (datos.fecha_salida - datos.fecha_entrada).days
    tarifa_aplicada = habitacion.tarifa_noche
    total_estimado = (tarifa_aplicada * noches).quantize(Decimal("0.01"))

    reserva = Reserva(
        codigo_reserva=repository.siguiente_codigo_reserva(db),
        cliente_titular_id=datos.cliente_titular_id,
        habitacion_id=habitacion.id,
        fecha_entrada=datos.fecha_entrada,
        fecha_salida=datos.fecha_salida,
        noches=noches,
        tarifa_aplicada=tarifa_aplicada,
        total_estimado=total_estimado,
        estado=CONFIRMADA,
        usuario_registro_id=usuario.id,
        fecha_registro=datetime.now(UTC),
    )
    db.add(reserva)
    db.commit()
    return reserva


def cancelar_reserva(db: Session, reserva_id: int, motivo: str, usuario: Usuario) -> Reserva:
    reserva = repository.bloquear_reserva(db, reserva_id)
    if reserva is None:
        raise RecursoInexistente("La reserva indicada no existe.")
    if reserva.estado != CONFIRMADA:
        raise Conflicto("Solo se puede cancelar una reserva en estado confirmada.")
    if tiene_factura_vigente(db, reserva.id):
        raise Conflicto("No se puede cancelar la reserva porque tiene una factura emitida vigente.")

    reserva.estado = CANCELADA
    reserva.motivo_cancelacion = motivo
    reserva.usuario_cancelacion_id = usuario.id
    reserva.fecha_cancelacion = datetime.now(UTC)
    db.commit()
    return reserva


def registrar_check_in(db: Session, reserva_id: int) -> Reserva:
    reserva = repository.bloquear_reserva(db, reserva_id)
    if reserva is None:
        raise RecursoInexistente("La reserva indicada no existe.")
    if reserva.estado != CONFIRMADA:
        raise Conflicto("Solo se puede registrar el check-in de una reserva en estado confirmada.")
    if contar_huespedes_reserva(db, reserva.id) < 1:
        raise Conflicto("Para registrar el check-in la reserva debe tener al menos un huésped vinculado.")

    reserva.estado = EN_CURSO
    reserva.fecha_check_in = habitaciones_service.fecha_actual_hotel(db)
    db.commit()
    return reserva


def registrar_check_out(db: Session, reserva_id: int) -> Reserva:
    reserva = repository.bloquear_reserva(db, reserva_id)
    if reserva is None:
        raise RecursoInexistente("La reserva indicada no existe.")
    if reserva.estado != EN_CURSO:
        raise Conflicto("Solo se puede registrar el check-out de una reserva en curso.")

    reserva.estado = FINALIZADA
    reserva.fecha_check_out = habitaciones_service.fecha_actual_hotel(db)
    db.commit()
    return reserva
