from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints
from pydantic_core import PydanticCustomError

from app.configuracion.schema import TextoPostgres


def rechazar_vacio(valor: str) -> str:
    # Pydantic recorta los espacios después de comprobar el largo mínimo: «   » llegaría vacío.
    if not valor:
        raise PydanticCustomError("texto_vacio", "El texto no puede estar vacío.")
    return valor


def texto(maximo: int):
    return Annotated[
        TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=maximo),
        AfterValidator(rechazar_vacio),
    ]


Concepto = texto(250)
Proveedor = texto(120)
Comprobante = texto(50)


class GastoNuevo(BaseModel):
    fecha: date
    concepto: Concepto
    importe: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    cuenta_id: int = Field(gt=0)
    proveedor: Proveedor
    comprobante: Comprobante


class ReversoNuevo(BaseModel):
    motivo: Concepto


class MovimientoPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    tipo: str
    fecha: date
    concepto: str
    referencia: str
    importe: Decimal
    cuenta_id: int
    pago_id: int | None
    factura_id: int | None
    reserva_id: int | None
    proveedor: str | None
    comprobante: str | None
    movimiento_original_id: int | None
    motivo: str | None
    usuario_id: int
    registrado_en: datetime
