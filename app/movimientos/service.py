"""Movimientos económicos: ingresos por cobro, gastos operativos y reversos.

Las funciones ``registrar_ingreso_de_pago`` y ``registrar_reverso_de_ingreso`` forman el contrato
con Pagos (BE-08). No hacen ``commit``: se ejecutan con la sesión y la transacción del pago, de modo
que pago, ingreso y saldo se confirman juntos o se revierten juntos.
"""
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.configuracion import repository as configuracion_repository
from app.configuracion.model import Usuario
from app.configuracion.service import Conflicto, RecursoInexistente, preparar_cuenta_para_movimiento
from app.facturacion.model import Factura, Pago
from app.habitaciones.service import DatosInvalidos
from app.movimientos import repository
from app.movimientos.model import GASTO, INGRESO, REVERSO, Movimiento
from app.movimientos.schema import GastoNuevo
from app.reservas.model import Reserva


def fecha_del_hotel(db: Session, momento: datetime | None = None) -> date:
    """Fecha de calendario del hotel (zona horaria de los parámetros) para un instante dado."""
    momento = momento or datetime.now(UTC)
    parametros = configuracion_repository.obtener_parametros(db)
    if parametros is not None and parametros.zona_horaria:
        return momento.astimezone(ZoneInfo(parametros.zona_horaria)).date()
    return momento.astimezone(UTC).date()


def registrar_ingreso_de_pago(db: Session, pago: Pago, factura: Factura, usuario: Usuario) -> Movimiento:
    """RF-MOV-01. Requiere que el pago ya tenga ``id`` (``flush``) y no confirma la transacción."""
    cuenta = preparar_cuenta_para_movimiento(db, "ingreso")
    if repository.ingreso_de_pago(db, pago.id) is not None:
        raise Conflicto("El pago ya tiene un ingreso registrado.")
    reserva = db.get(Reserva, factura.reserva_id)
    ingreso = Movimiento(
        tipo=INGRESO,
        fecha=fecha_del_hotel(db, pago.fecha_registro),
        concepto=f"Cobro factura N.º {factura.numero} – reserva {reserva.codigo_reserva}",
        referencia=pago.referencia or f"PAGO-{pago.id}",
        importe=pago.importe,
        cuenta_id=cuenta.id,
        pago_id=pago.id,
        factura_id=factura.id,
        reserva_id=factura.reserva_id,
        usuario_id=usuario.id,
        registrado_en=pago.fecha_registro,
    )
    db.add(ingreso)
    db.flush()
    return ingreso


def registrar_reverso_de_ingreso(db: Session, pago: Pago, motivo: str, usuario: Usuario) -> Movimiento:
    """RF-MOV-03 para ingresos. Solo se invoca al anular un pago (RF-FAC-05); no confirma la transacción."""
    ingreso = repository.ingreso_de_pago(db, pago.id, bloquear=True)
    if ingreso is None:
        raise Conflicto("El pago no tiene un ingreso que reversar.")
    return crear_reverso(db, ingreso, motivo, usuario)


def registrar_gasto(db: Session, datos: GastoNuevo, usuario: Usuario) -> Movimiento:
    """RF-MOV-02."""
    if datos.fecha > fecha_del_hotel(db):
        raise DatosInvalidos("La fecha del gasto no puede ser futura.")
    cuenta = preparar_cuenta_para_movimiento(db, GASTO, datos.cuenta_id)
    comprobar_comprobante_nuevo(db, datos.proveedor, datos.comprobante)
    gasto = Movimiento(
        tipo=GASTO,
        fecha=datos.fecha,
        concepto=datos.concepto,
        referencia=datos.comprobante,
        importe=datos.importe,
        cuenta_id=cuenta.id,
        proveedor=datos.proveedor,
        comprobante=datos.comprobante,
        usuario_id=usuario.id,
        registrado_en=datetime.now(UTC),
    )
    db.add(gasto)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        comprobar_comprobante_nuevo(db, datos.proveedor, datos.comprobante)
        raise Conflicto("El comprobante ya está registrado para este proveedor.") from error
    return gasto


def comprobar_comprobante_nuevo(db: Session, proveedor: str, comprobante: str) -> None:
    existente = repository.buscar_gasto(db, proveedor, comprobante)
    if existente is not None:
        raise Conflicto(
            f"El comprobante {comprobante} del proveedor {proveedor} ya está registrado en el gasto N.º {existente.id}."
        )


def reversar_movimiento(db: Session, movimiento_id: int, motivo: str, usuario: Usuario) -> Movimiento:
    """RF-MOV-03 manual: solo gastos. Los ingresos se reversan al anular el pago."""
    original = repository.bloquear(db, movimiento_id)
    if original is None:
        raise RecursoInexistente("El movimiento indicado no existe.")
    if original.tipo == INGRESO:
        raise Conflicto("Los ingresos solo se reversan anulando el pago correspondiente.")
    if original.tipo == REVERSO:
        raise Conflicto("Un reverso no puede reversarse.")
    reverso = crear_reverso(db, original, motivo, usuario)
    db.commit()
    return reverso


def crear_reverso(db: Session, original: Movimiento, motivo: str, usuario: Usuario) -> Movimiento:
    """Movimiento del mismo importe y signo contrario, en la cuenta original aunque esté inactiva."""
    previo = repository.reverso_de(db, original.id)
    if previo is not None:
        raise Conflicto(f"El movimiento ya fue reversado mediante el movimiento N.º {previo.id}.")
    ahora = datetime.now(UTC)
    reverso = Movimiento(
        tipo=REVERSO,
        fecha=fecha_del_hotel(db, ahora),
        concepto=f"Reverso: {original.concepto}"[:250],
        referencia=original.referencia,
        importe=-original.importe,
        cuenta_id=original.cuenta_id,
        pago_id=original.pago_id,
        factura_id=original.factura_id,
        reserva_id=original.reserva_id,
        movimiento_original_id=original.id,
        motivo=motivo,
        usuario_id=usuario.id,
        registrado_en=ahora,
    )
    db.add(reverso)
    db.flush()
    return reverso


def consultar_movimiento(db: Session, movimiento_id: int) -> Movimiento:
    movimiento = repository.buscar(db, movimiento_id)
    if movimiento is None:
        raise RecursoInexistente("El movimiento indicado no existe.")
    return movimiento


def listar_movimientos(
    db: Session,
    *,
    fecha_desde: date | None = None,
    fecha_hasta: date | None = None,
    tipo: str | None = None,
    cuenta_id: int | None = None,
) -> list[Movimiento]:
    if fecha_desde is not None and fecha_hasta is not None and fecha_hasta < fecha_desde:
        raise DatosInvalidos("La fecha final no puede ser anterior a la fecha inicial.")
    return repository.listar(db, fecha_desde=fecha_desde, fecha_hasta=fecha_hasta, tipo=tipo, cuenta_id=cuenta_id)
