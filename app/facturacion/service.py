from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.configuracion.model import Usuario
from app.configuracion.service import Conflicto, RecursoInexistente, preparar_operacion_monetaria
from app.facturacion import repository
from app.facturacion.model import Factura, Pago
from app.facturacion.schema import PagoNuevo
from app.movimientos.service import registrar_ingreso_de_pago, registrar_reverso_de_ingreso
from app.reservas.model import CONFIRMADA, EN_CURSO

CENTAVO = Decimal("0.01")


def emitir_factura(db: Session, reserva_id: int, usuario: Usuario) -> Factura:
    reserva = repository.bloquear_reserva(db, reserva_id)
    if reserva is None:
        raise RecursoInexistente("La reserva indicada no existe.")
    if reserva.estado not in (CONFIRMADA, EN_CURSO):
        raise Conflicto("Solo se puede facturar una reserva confirmada o en curso.")
    if repository.factura_vigente(db, reserva_id):
        raise Conflicto("La reserva ya tiene una factura emitida vigente.")
    parametros = preparar_operacion_monetaria(db)
    subtotal = reserva.total_estimado.quantize(CENTAVO)
    impuesto = (subtotal * parametros.impuesto / Decimal("100")).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    total = subtotal + impuesto
    factura = Factura(numero=repository.siguiente_numero(db), reserva_id=reserva.id,
        subtotal=subtotal, impuesto_porcentaje=parametros.impuesto, impuesto=impuesto,
        total=total, saldo=total, moneda=parametros.moneda, estado="emitida",
        usuario_emision_id=usuario.id, fecha_emision=datetime.now(UTC))
    db.add(factura)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise Conflicto("La reserva ya tiene una factura emitida vigente.") from error
    return factura


def anular_factura(db: Session, factura_id: int, motivo: str, usuario: Usuario) -> Factura:
    factura = repository.bloquear_factura(db, factura_id)
    if factura is None:
        raise RecursoInexistente("La factura indicada no existe.")
    if factura.estado != "emitida":
        raise Conflicto("Solo se puede anular una factura emitida.")
    if any(p.estado == "vigente" for p in repository.pagos_factura(db, factura.id)):
        raise Conflicto("No se puede anular una factura con pagos vigentes.")
    factura.estado = "anulada"
    factura.motivo_anulacion = motivo
    factura.usuario_anulacion_id = usuario.id
    factura.fecha_anulacion = datetime.now(UTC)
    db.commit()
    return factura


def listar_facturas(db: Session) -> list[Factura]:
    return repository.listar(db)


def registrar_pago(db: Session, factura_id: int, datos: PagoNuevo, usuario: Usuario) -> Pago:
    factura = repository.bloquear_factura(db, factura_id)
    if factura is None:
        raise RecursoInexistente("La factura indicada no existe.")
    if factura.estado != "emitida":
        raise Conflicto("Solo se puede cobrar una factura emitida.")
    if datos.importe > factura.saldo:
        raise Conflicto("El importe del pago no puede superar el saldo de la factura.")
    referencia = datos.referencia
    if datos.forma_pago != "efectivo" and not referencia:
        raise Conflicto("Indica una referencia para el pago con tarjeta o transferencia.")
    if referencia and repository.referencia_usada(db, datos.forma_pago, referencia):
        raise Conflicto("La referencia ya fue registrada para esta forma de pago.")
    pago = Pago(factura_id=factura.id, forma_pago=datos.forma_pago, referencia=referencia,
        importe=datos.importe, estado="vigente", usuario_registro_id=usuario.id, fecha_registro=datetime.now(UTC))
    db.add(pago)
    db.flush()
    registrar_ingreso_de_pago(db, pago, factura, usuario)
    factura.saldo -= pago.importe
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise Conflicto("La referencia ya fue registrada o el cobro entró en conflicto.") from error
    return pago


def anular_pago(db: Session, factura_id: int, pago_id: int, motivo: str, usuario: Usuario) -> Pago:
    factura = repository.bloquear_factura(db, factura_id)
    if factura is None:
        raise RecursoInexistente("La factura indicada no existe.")
    pago = db.get(Pago, pago_id, with_for_update=True)
    if pago is None or pago.factura_id != factura.id:
        raise RecursoInexistente("El pago indicado no existe para esta factura.")
    if pago.estado != "vigente":
        raise Conflicto("El pago ya está anulado.")
    pago.estado = "anulado"
    pago.motivo_anulacion = motivo
    pago.usuario_anulacion_id = usuario.id
    pago.fecha_anulacion = datetime.now(UTC)
    factura.saldo += pago.importe
    registrar_reverso_de_ingreso(db, pago, motivo, usuario)
    db.commit()
    return pago
