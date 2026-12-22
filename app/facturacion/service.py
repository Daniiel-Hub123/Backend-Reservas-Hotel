from datetime import UTC, datetime
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.configuracion.model import Usuario
from app.configuracion.service import Conflicto, RecursoInexistente, consultar_parametros, preparar_operacion_monetaria
from app.facturacion import repository
from app.facturacion.model import Factura, LineaFactura, Pago
from app.facturacion.schema import CalculoFactura, DatosFactura, LineaPublica, PagoNuevo
from app.habitaciones.service import DatosInvalidos
from app.movimientos.service import registrar_ingreso_de_pago, registrar_reverso_de_ingreso
from app.reservas.model import CANCELADA, Reserva

CENTAVO = Decimal("0.01")
TOTAL_MAXIMO = Decimal("9999999999.99")


def verificar_reserva(db: Session, reserva: Reserva | None) -> Reserva:
    if reserva is None:
        raise RecursoInexistente("La reserva indicada no existe.")
    if reserva.estado == CANCELADA:
        raise Conflicto("No se puede facturar una reserva cancelada.")
    vigente = repository.factura_vigente(db, reserva.id)
    if vigente is not None:
        raise Conflicto(f"La reserva ya tiene la factura vigente {vigente.numero}.")
    return reserva


def calcular_totales(reserva: Reserva, datos: DatosFactura, porcentaje: Decimal, moneda: str) -> CalculoFactura:
    lineas = [LineaPublica(
        concepto="Hospedaje", cantidad=reserva.noches, precio_unitario=reserva.tarifa_aplicada,
        subtotal=reserva.noches * reserva.tarifa_aplicada,
    )]
    for adicional in datos.lineas_adicionales:
        precio = adicional.precio_unitario.quantize(CENTAVO)
        lineas.append(LineaPublica(
            concepto=adicional.concepto, cantidad=adicional.cantidad,
            precio_unitario=precio, subtotal=adicional.cantidad * precio,
        ))
    subtotal = sum(linea.subtotal for linea in lineas)
    impuesto = (subtotal * porcentaje / Decimal("100")).quantize(CENTAVO, rounding=ROUND_HALF_UP)
    total = subtotal + impuesto
    if total > TOTAL_MAXIMO:
        raise DatosInvalidos("El total de la factura supera el límite. Reduce cantidades o precios.")
    return CalculoFactura(
        reserva_id=reserva.id, cliente_titular_id=reserva.cliente_titular_id, habitacion_id=reserva.habitacion_id,
        lineas=lineas, subtotal=subtotal, impuesto_porcentaje=porcentaje, impuesto=impuesto,
        total=total, moneda=moneda,
    )


def calcular_factura(db: Session, reserva_id: int, datos: DatosFactura) -> CalculoFactura:
    reserva = verificar_reserva(db, db.get(Reserva, reserva_id))
    parametros = consultar_parametros(db)
    return calcular_totales(reserva, datos, parametros.impuesto, parametros.moneda)


def emitir_factura(db: Session, reserva_id: int, datos: DatosFactura, usuario: Usuario) -> Factura:
    reserva = verificar_reserva(db, repository.bloquear_reserva(db, reserva_id))
    parametros = preparar_operacion_monetaria(db)
    calculo = calcular_totales(reserva, datos, parametros.impuesto, parametros.moneda)
    factura = Factura(
        numero=repository.siguiente_numero(db), reserva=reserva,
        subtotal=calculo.subtotal, impuesto_porcentaje=calculo.impuesto_porcentaje, impuesto=calculo.impuesto,
        total=calculo.total, saldo=calculo.total, moneda=calculo.moneda, estado="emitida",
        usuario_emision_id=usuario.id, fecha_emision=datetime.now(UTC),
        lineas=[LineaFactura(concepto=linea.concepto, cantidad=linea.cantidad, precio_unitario=linea.precio_unitario)
                for linea in calculo.lineas],
    )
    db.add(factura)
    db.commit()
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
    if datos.importe <= 0:
        raise DatosInvalidos(f"Escribe un importe mayor que 0.00. Saldo pendiente: {factura.saldo:.2f}.")
    if datos.importe > factura.saldo:
        raise Conflicto(f"El importe del pago no puede superar el saldo de la factura ({factura.saldo:.2f}).")
    referencia = datos.referencia
    if datos.forma_pago != "efectivo" and not referencia:
        raise Conflicto("Indica una referencia para el pago con tarjeta o transferencia.")
    if referencia:
        previo = repository.buscar_referencia(db, datos.forma_pago, referencia)
        if previo is not None:
            raise Conflicto(f"La referencia ya está registrada en el pago N.º {previo}.")
    pago = Pago(factura_id=factura.id, forma_pago=datos.forma_pago, referencia=referencia,
        importe=datos.importe, estado="vigente", usuario_registro_id=usuario.id, fecha_registro=datetime.now(UTC))
    db.add(pago)
    try:
        db.flush()
        registrar_ingreso_de_pago(db, pago, factura, usuario)
        factura.saldo -= pago.importe
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "uq_pago_referencia":
            previo = repository.buscar_referencia(db, datos.forma_pago, referencia)
            raise Conflicto(f"La referencia ya está registrada en el pago N.º {previo}.") from error
        raise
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
