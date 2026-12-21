from typing import Annotated

from fastapi import APIRouter, Depends

from app.configuracion.controller import BaseDatos, requerir_perfiles
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, Usuario
from app.facturacion import service
from app.facturacion.schema import Anulacion, FacturaPublica, PagoNuevo, PagoPublico

router = APIRouter(prefix="/api/v1", tags=["Facturación y pagos"])
facturador = Annotated[Usuario, Depends(requerir_perfiles(RECEPCIONISTA, ADMINISTRADOR))]
contabilidad = Annotated[Usuario, Depends(requerir_perfiles(CONTABILIDAD, ADMINISTRADOR))]


@router.get("/facturas", response_model=list[FacturaPublica])
def listar(db: BaseDatos, _: contabilidad):
    return service.listar_facturas(db)


@router.post("/reservas/{reserva_id}/factura", response_model=FacturaPublica, status_code=201)
def emitir(reserva_id: int, db: BaseDatos, usuario: facturador):
    return service.emitir_factura(db, reserva_id, usuario)


@router.post("/facturas/{factura_id}/anular", response_model=FacturaPublica)
def anular(factura_id: int, datos: Anulacion, db: BaseDatos, usuario: contabilidad):
    return service.anular_factura(db, factura_id, datos.motivo, usuario)


@router.post("/facturas/{factura_id}/pagos", response_model=PagoPublico, status_code=201)
def pagar(factura_id: int, datos: PagoNuevo, db: BaseDatos, usuario: facturador):
    return service.registrar_pago(db, factura_id, datos, usuario)


@router.post("/facturas/{factura_id}/pagos/{pago_id}/anular", response_model=PagoPublico)
def anular_pago(factura_id: int, pago_id: int, datos: Anulacion, db: BaseDatos, usuario: contabilidad):
    return service.anular_pago(db, factura_id, pago_id, datos.motivo, usuario)
