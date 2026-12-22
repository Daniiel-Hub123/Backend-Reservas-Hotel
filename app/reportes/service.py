"""Reportes de solo lectura: libro diario, registro de huéspedes y ocupación."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from itertools import groupby, pairwise

from sqlalchemy.orm import Session

from app.configuracion.service import Conflicto, RecursoInexistente
from app.habitaciones import repository as habitaciones_repository
from app.habitaciones.model import HABILITADA
from app.habitaciones.service import DatosInvalidos
from app.movimientos.model import GASTO, INGRESO, REVERSO
from app.reportes import repository
from app.reportes.schema import (
    LibroDiario, LineaHuesped, LineaLibroDiario, OcupacionDia, OcupacionTipo, RegistroHuespedes, ReporteOcupacion,
)

CERO = Decimal("0.00")
MAXIMO_DIAS_OCUPACION = 366
MENSAJE_SIN_MOVIMIENTOS = "No se encontraron movimientos para el período seleccionado"
MENSAJE_SIN_HUESPEDES = "No se encontraron huéspedes para el período seleccionado"


def validar_rango(fecha_inicio: date | None, fecha_fin: date | None) -> None:
    if fecha_inicio is not None and fecha_fin is not None and fecha_inicio > fecha_fin:
        raise DatosInvalidos("La fecha de inicio no puede ser posterior a la fecha de cierre.")


def libro_diario(db: Session, fecha_inicio: date, fecha_fin: date) -> LibroDiario:
    """RF-REP-01. Debe: gastos y reversos de ingresos. Haber: ingresos y reversos de gastos."""
    validar_rango(fecha_inicio, fecha_fin)
    lineas: list[LineaLibroDiario] = []
    total_debe = total_haber = CERO
    for movimiento, cuenta, usuario, tipo_original in repository.movimientos_del_periodo(db, fecha_inicio, fecha_fin):
        importe = abs(movimiento.importe)
        va_al_debe = movimiento.tipo == GASTO or (movimiento.tipo == REVERSO and tipo_original == INGRESO)
        debe, haber = (importe, CERO) if va_al_debe else (CERO, importe)
        total_debe += debe
        total_haber += haber
        lineas.append(LineaLibroDiario(
            movimiento_id=movimiento.id, fecha=movimiento.fecha, tipo=movimiento.tipo,
            referencia=movimiento.referencia, concepto=movimiento.concepto,
            cuenta_codigo=cuenta.codigo, cuenta_nombre=cuenta.nombre, usuario=usuario.nombre_completo,
            debe=debe, haber=haber,
        ))
    return LibroDiario(
        fecha_inicio=fecha_inicio, fecha_fin=fecha_fin, lineas=lineas,
        total_debe=total_debe, total_haber=total_haber, resultado_neto=total_haber - total_debe,
        mensaje=None if lineas else MENSAJE_SIN_MOVIMIENTOS,
    )


def registro_huespedes(
    db: Session, fecha_inicio: date | None, fecha_fin: date | None, numero_habitacion: str | None
) -> RegistroHuespedes:
    """RF-REP-02. Huéspedes de estadías en curso o finalizadas, de la entrada más reciente a la más antigua."""
    validar_rango(fecha_inicio, fecha_fin)
    habitacion_id = None
    if numero_habitacion is not None:
        habitacion = habitaciones_repository.buscar_por_numero(db, numero_habitacion)
        if habitacion is None:
            raise RecursoInexistente("La habitación indicada no existe.")
        habitacion_id = habitacion.id
    huespedes = [
        LineaHuesped(
            huesped_id=huesped.id, nombre_completo=huesped.nombre_completo, documento=huesped.documento,
            nacionalidad=huesped.nacionalidad, habitacion=habitacion.numero, reserva_codigo=reserva.codigo_reserva,
            fecha_entrada=reserva.fecha_entrada, fecha_salida=reserva.fecha_salida,
            fecha_check_in=reserva.fecha_check_in, fecha_check_out=reserva.fecha_check_out,
        )
        for huesped, reserva, habitacion in repository.huespedes_alojados(db, fecha_inicio, fecha_fin, habitacion_id)
    ]
    mensaje = None
    if not huespedes:
        mensaje = (
            f"No existen registros para la habitación {numero_habitacion} en el período seleccionado"
            if numero_habitacion is not None else MENSAJE_SIN_HUESPEDES
        )
    return RegistroHuespedes(
        fecha_inicio=fecha_inicio, fecha_fin=fecha_fin, habitacion=numero_habitacion,
        huespedes=huespedes, mensaje=mensaje,
    )


def porcentaje(ocupadas: int, disponibles: int) -> Decimal:
    if disponibles == 0:
        return CERO
    return (Decimal(ocupadas) * 100 / Decimal(disponibles)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def habitaciones_por_noche(
    db: Session, fecha_inicio: date, fecha_fin: date,
) -> tuple[dict[date, set[int]], dict[int, str]]:
    fin_exclusivo = fecha_fin + timedelta(days=1)
    calendario = {fecha_inicio + timedelta(days=n): set() for n in range((fin_exclusivo - fecha_inicio).days)}
    tipo_de = {}
    historial = repository.historial_habitaciones_hasta(db, fecha_fin)
    for habitacion_id, estados in groupby(historial, key=lambda fila: fila[0].habitacion_id):
        eventos = [(estado.desde or fecha_inicio, estado.estado) for estado, _ in estados]
        for (desde, estado), (hasta, _) in pairwise([*eventos, (fin_exclusivo, None)]):
            if estado != HABILITADA:
                continue
            primer_dia = max(desde, fecha_inicio)
            for n in range((hasta - primer_dia).days):
                calendario[primer_dia + timedelta(days=n)].add(habitacion_id)
    for estado, tipo in historial:
        tipo_de[estado.habitacion_id] = tipo
    return calendario, tipo_de


def reporte_ocupacion(db: Session, fecha_inicio: date, fecha_fin: date, detalle: str) -> ReporteOcupacion:
    """RF-REP-03. Ocupación = noches ocupadas / noches disponibles × 100.

    Cada fecha del rango cuenta como una noche. Las noches disponibles suman las habitaciones habilitadas
    de cada día y las ocupadas provienen de estadías en curso o finalizadas.
    """
    validar_rango(fecha_inicio, fecha_fin)
    if (fecha_fin - fecha_inicio).days + 1 > MAXIMO_DIAS_OCUPACION or fecha_fin == date.max:
        raise DatosInvalidos(f"El período no puede superar {MAXIMO_DIAS_OCUPACION} días.")
    calendario, tipo_de = habitaciones_por_noche(db, fecha_inicio, fecha_fin)
    total_disponibles = sum(len(ids) for ids in calendario.values())
    if not total_disponibles:
        raise Conflicto("Configuración incompleta: registra y habilita habitaciones antes de generar este reporte.")

    ids_disponibles = set().union(*calendario.values())
    ocupadas_por_dia: dict[date, set[int]] = defaultdict(set)
    ocupadas_por_tipo: Counter[str] = Counter()
    for reserva in repository.estadias_que_tocan(db, fecha_inicio, fecha_fin, ids_disponibles):
        primera = max(reserva.fecha_check_in or reserva.fecha_entrada, fecha_inicio)
        salida = reserva.fecha_check_out or reserva.fecha_salida
        ultima = min(salida - timedelta(days=1), fecha_fin)
        for n in range((ultima - primera).days + 1):
            dia = primera + timedelta(days=n)
            if reserva.habitacion_id in calendario[dia]:
                ocupadas_por_dia[dia].add(reserva.habitacion_id)

    total_ocupadas = sum(len(ids) for ids in ocupadas_por_dia.values())
    reporte = ReporteOcupacion(
        fecha_inicio=fecha_inicio, fecha_fin=fecha_fin, detalle=detalle,
        noches_disponibles=total_disponibles, noches_ocupadas=total_ocupadas,
        porcentaje=porcentaje(total_ocupadas, total_disponibles),
    )
    if detalle == "diario":
        reporte.detalle_diario = [
            OcupacionDia(
                fecha=dia, noches_disponibles=len(ids), noches_ocupadas=len(ocupadas_por_dia[dia]),
                porcentaje=porcentaje(len(ocupadas_por_dia[dia]), len(ids)),
            )
            for dia, ids in calendario.items()
        ]
    else:
        habitaciones_por_tipo = Counter(tipo_de[id_] for id_ in ids_disponibles)
        noches_por_tipo = Counter(tipo_de[id_] for ids in calendario.values() for id_ in ids)
        ocupadas_por_tipo.update(tipo_de[id_] for ids in ocupadas_por_dia.values() for id_ in ids)
        reporte.detalle_por_tipo = [
            OcupacionTipo(
                tipo=tipo, habitaciones=cantidad, noches_disponibles=noches_por_tipo[tipo],
                noches_ocupadas=ocupadas_por_tipo[tipo],
                porcentaje=porcentaje(ocupadas_por_tipo[tipo], noches_por_tipo[tipo]),
            )
            for tipo, cantidad in sorted(habitaciones_por_tipo.items())
        ]
    return reporte
