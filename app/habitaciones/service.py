from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.configuracion import repository as configuracion_repository
from app.configuracion.service import Conflicto, RecursoInexistente
from app.habitaciones import repository
from app.habitaciones.model import FUERA_DE_SERVICIO, MANTENIMIENTO, Habitacion
from app.habitaciones.schema import DatosHabitacion


def fecha_actual_hotel(db: Session) -> date:
    parametros = configuracion_repository.obtener_parametros(db)
    if parametros is not None and parametros.zona_horaria:
        return datetime.now(ZoneInfo(parametros.zona_horaria)).date()
    return datetime.now(UTC).date()


def consultar_reservas_vigentes_en_conflicto(db: Session, habitacion_id: int, desde_fecha: date) -> list[str]:
    """Punto de integración con BE-04 para verificar reservas confirmadas o en curso."""
    return []


def listar_habitaciones(db: Session) -> list[Habitacion]:
    return repository.listar_habitaciones(db)


def consultar_habitacion(db: Session, habitacion_id: int) -> Habitacion:
    habitacion = repository.buscar_habitacion(db, habitacion_id)
    if habitacion is None:
        raise RecursoInexistente("La habitación indicada no existe.")
    return habitacion


def registrar_habitacion(db: Session, datos: DatosHabitacion) -> Habitacion:
    if repository.buscar_por_numero(db, datos.numero) is not None:
        raise Conflicto("El número de habitación ya está registrado.")

    habitacion = Habitacion(**datos.model_dump())
    db.add(habitacion)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "uq_habitacion_numero":
            raise Conflicto("El número de habitación ya está registrado.") from error
        raise
    return habitacion


def cambiar_estado_habitacion(db: Session, habitacion_id: int, estado_operativo: str) -> Habitacion:
    habitacion = repository.bloquear_habitacion(db, habitacion_id)
    if habitacion is None:
        raise RecursoInexistente("La habitación indicada no existe.")

    if estado_operativo in (MANTENIMIENTO, FUERA_DE_SERVICIO):
        conflictos = consultar_reservas_vigentes_en_conflicto(db, habitacion.id, fecha_actual_hotel(db))
        if conflictos:
            codigos = ", ".join(conflictos)
            raise Conflicto(
                f"No se puede cambiar el estado de la habitación {habitacion.numero} "
                f"porque tiene reservas vigentes en conflicto: {codigos}."
            )

    habitacion.estado_operativo = estado_operativo
    db.commit()
    return habitacion
