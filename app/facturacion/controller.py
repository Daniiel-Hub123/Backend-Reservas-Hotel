from typing import Annotated

from fastapi import APIRouter, Depends

from app.configuracion.controller import ADMIN, BaseDatos, requerir_perfiles
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, Usuario
from app.facturacion import service
from app.facturacion.schema import Anulacion, CalculoFactura, DatosFactura, FacturaPublica, PagoNuevo, PagoPublico

router = APIRouter(prefix="/api/v1", tags=["Facturación y pagos"])
recepcion = Annotated[Usuario, Depends(requerir_perfiles(RECEPCIONISTA))]
administrador = Annotated[Usuario, Depends(requerir_perfiles(ADMINISTRADOR))]
consulta = Annotated[Usuario, Depends(requerir_perfiles(RECEPCIONISTA, CONTABILIDAD, ADMINISTRADOR))]
FACTURACION = {
    **ADMIN,
    404: {"description": "La reserva, la factura, el pago o la configuración indicada no existe."},
    409: {"description": "La operación entra en conflicto con el estado, saldo o referencia."},
}


@router.get("/facturas", response_model=list[FacturaPublica], responses=ADMIN)
def listar(db: BaseDatos, _: consulta):
    return service.listar_facturas(db)


@router.post("/reservas/{reserva_id}/factura/calcular", response_model=CalculoFactura, responses=FACTURACION)
def calcular(reserva_id: int, db: BaseDatos, _: recepcion, datos: DatosFactura | None = None):
    return service.calcular_factura(db, reserva_id, datos or DatosFactura())


@router.post("/reservas/{reserva_id}/factura", response_model=FacturaPublica, status_code=201, responses=FACTURACION)
def emitir(reserva_id: int, db: BaseDatos, usuario: recepcion, datos: DatosFactura | None = None):
    return service.emitir_factura(db, reserva_id, datos or DatosFactura(), usuario)


@router.post("/facturas/{factura_id}/anular", response_model=FacturaPublica, responses=FACTURACION)
def anular(factura_id: int, datos: Anulacion, db: BaseDatos, usuario: administrador):
    return service.anular_factura(db, factura_id, datos.motivo, usuario)


@router.post("/facturas/{factura_id}/pagos", response_model=PagoPublico, status_code=201, responses=FACTURACION)
def pagar(factura_id: int, datos: PagoNuevo, db: BaseDatos, usuario: recepcion):
    return service.registrar_pago(db, factura_id, datos, usuario)


@router.post("/facturas/{factura_id}/pagos/{pago_id}/anular", response_model=PagoPublico, responses=FACTURACION)
def anular_pago(factura_id: int, pago_id: int, datos: Anulacion, db: BaseDatos, usuario: administrador):
    return service.anular_pago(db, factura_id, pago_id, datos.motivo, usuario)
