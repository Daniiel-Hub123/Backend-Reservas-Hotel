from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.configuracion import repository as configuracion_repository
from app.configuracion import service as configuracion_service
from app.configuracion.service import Conflicto, RecursoInexistente
from app.habitaciones import repository
from app.habitaciones.model import FUERA_DE_SERVICIO, MANTENIMIENTO, EstadoHabitacionHistorico, Habitacion
from app.habitaciones.schema import DatosHabitacion, DisponibilidadRespuesta
from app.reservas import repository as reservas_repository

MENSAJE_SIN_DISPONIBILIDAD = "No existen habitaciones disponibles para las fechas seleccionadas"


class DatosInvalidos(Exception):
    pass


def fecha_actual_en_zona(zona_horaria: str) -> date:
    return datetime.now(ZoneInfo(zona_horaria)).date()


def fecha_actual_hotel(db: Session) -> date:
    parametros = configuracion_repository.obtener_parametros(db)
    if parametros is not None and parametros.zona_horaria:
        return fecha_actual_en_zona(parametros.zona_horaria)
    return datetime.now(UTC).date()


def hay_solapamiento_fechas(
    entrada_existente: date,
    salida_existente: date,
    entrada_solicitada: date,
    salida_solicitada: date,
) -> bool:
    return entrada_existente < salida_solicitada and salida_existente > entrada_solicitada


def consultar_reservas_vigentes_en_conflicto(db: Session, habitacion_id: int, desde_fecha: date) -> list[str]:
    """Consulta reservas confirmadas o en curso que bloquean mantenimiento o fuera de servicio."""
    return reservas_repository.listar_codigos_reservas_vigentes_desde(db, habitacion_id, desde_fecha)


def consultar_habitaciones_ocupadas_en_rango(
    db: Session, fecha_entrada: date, fecha_salida: date
) -> set[int]:
    """Consulta habitaciones ocupadas por reservas confirmadas o en curso en el rango."""
    return reservas_repository.listar_habitaciones_ocupadas_en_rango(db, fecha_entrada, fecha_salida)


def listar_habitaciones(db: Session) -> list[Habitacion]:
    return repository.listar_habitaciones(db)


def consultar_habitacion(db: Session, habitacion_id: int) -> Habitacion:
    habitacion = repository.buscar_habitacion(db, habitacion_id)
    if habitacion is None:
        raise RecursoInexistente("La habitación indicada no existe.")
    return habitacion


def consultar_disponibilidad(
    db: Session,
    fecha_entrada: date,
    fecha_salida: date,
    tipo: str | None = None,
    capacidad_minima: int | None = None,
) -> DisponibilidadRespuesta:
    parametros = configuracion_service.consultar_parametros(db)
    hoy = fecha_actual_en_zona(parametros.zona_horaria)

    if fecha_entrada < hoy:
        raise DatosInvalidos("La fecha de entrada no puede ser anterior a la fecha actual.")
    if fecha_salida <= fecha_entrada:
        raise DatosInvalidos("La fecha de salida debe ser posterior a la fecha de entrada.")
    if tipo is not None and "\x00" in tipo:
        raise DatosInvalidos("Quita los caracteres nulos del filtro de tipo.")

    ocupadas = consultar_habitaciones_ocupadas_en_rango(db, fecha_entrada, fecha_salida)
    habitaciones = repository.listar_habitaciones_habilitadas(
        db,
        tipo=tipo,
        capacidad_minima=capacidad_minima,
        excluir_ids=ocupadas,
    )
    return DisponibilidadRespuesta(
        fecha_entrada=fecha_entrada,
        fecha_salida=fecha_salida,
        noches=(fecha_salida - fecha_entrada).days,
        hora_entrada=parametros.hora_entrada,
        hora_salida=parametros.hora_salida,
        mensaje=None if habitaciones else MENSAJE_SIN_DISPONIBILIDAD,
        habitaciones=habitaciones,
    )


def registrar_habitacion(db: Session, datos: DatosHabitacion) -> Habitacion:
    if repository.buscar_por_numero(db, datos.numero) is not None:
        raise Conflicto("El número de habitación ya está registrado.")

    habitacion = Habitacion(**datos.model_dump())
    db.add(habitacion)
    try:
        db.flush()
        db.add(EstadoHabitacionHistorico(
            habitacion_id=habitacion.id, desde=fecha_actual_hotel(db), estado=habitacion.estado_operativo,
        ))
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
    if habitacion.estado_operativo == estado_operativo:
        return habitacion

    hoy = fecha_actual_hotel(db)
    if estado_operativo in (MANTENIMIENTO, FUERA_DE_SERVICIO):
        conflictos = consultar_reservas_vigentes_en_conflicto(db, habitacion.id, hoy)
        if conflictos:
            codigos = ", ".join(conflictos)
            raise Conflicto(
                f"No se puede cambiar el estado de la habitación {habitacion.numero} "
                f"porque tiene reservas vigentes en conflicto: {codigos}."
            )

    habitacion.estado_operativo = estado_operativo
    db.add(EstadoHabitacionHistorico(habitacion_id=habitacion.id, desde=hoy, estado=estado_operativo))
    db.commit()
    return habitacion
