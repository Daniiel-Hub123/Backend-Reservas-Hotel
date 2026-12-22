from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.configuracion.schema import validar_texto_postgres
from app.reservas.schema import MotivoCancelacion

FormaPago = Literal["efectivo", "tarjeta", "transferencia"]
Texto = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=250),
                 AfterValidator(validar_texto_postgres)]
Referencia = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
                       AfterValidator(validar_texto_postgres)]


class DatosLinea(BaseModel):
    model_config = ConfigDict(extra="forbid")
    concepto: Texto
    cantidad: int = Field(gt=0, le=2147483647)
    precio_unitario: Decimal = Field(ge=0, max_digits=12, decimal_places=2)


class DatosFactura(BaseModel):
    model_config = ConfigDict(extra="forbid")
    lineas_adicionales: list[DatosLinea] = Field(default_factory=list)


class LineaPublica(DatosLinea):
    model_config = ConfigDict(from_attributes=True)
    subtotal: Decimal


class CalculoFactura(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    reserva_id: int
    cliente_titular_id: int
    habitacion_id: int
    lineas: list[LineaPublica]
    subtotal: Decimal
    impuesto_porcentaje: Decimal
    impuesto: Decimal
    total: Decimal
    moneda: str


class FacturaPublica(CalculoFactura):
    id: int
    numero: str
    saldo: Decimal
    estado: str
    estado_pago: Literal["pendiente", "parcial", "pagada"]
    fecha_emision: datetime
    motivo_anulacion: str | None
    usuario_anulacion_id: int | None
    fecha_anulacion: datetime | None


class PagoNuevo(BaseModel):
    forma_pago: FormaPago
    referencia: Referencia | None = None
    importe: Decimal = Field(max_digits=12, decimal_places=2)


class PagoPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    factura_id: int
    forma_pago: str
    referencia: str | None
    importe: Decimal
    estado: str
    fecha_registro: datetime
    motivo_anulacion: str | None
    usuario_anulacion_id: int | None
    fecha_anulacion: datetime | None


class Anulacion(BaseModel):
    motivo: MotivoCancelacion
