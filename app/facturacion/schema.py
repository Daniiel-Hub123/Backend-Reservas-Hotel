from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

FormaPago = Literal["efectivo", "tarjeta", "transferencia"]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250)]


class FacturaPublica(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    numero: str
    reserva_id: int
    subtotal: Decimal
    impuesto_porcentaje: Decimal
    impuesto: Decimal
    total: Decimal
    saldo: Decimal
    moneda: str
    estado: str
    fecha_emision: datetime


class PagoNuevo(BaseModel):
    forma_pago: FormaPago
    referencia: Annotated[str | None, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)] = None
    importe: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class PagoPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    factura_id: int
    forma_pago: str
    referencia: str | None
    importe: Decimal
    estado: str
    fecha_registro: datetime


class Anulacion(BaseModel):
    motivo: Texto
