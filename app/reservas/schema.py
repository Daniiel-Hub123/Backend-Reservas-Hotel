from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.configuracion.schema import validar_texto_postgres

EstadoReserva = Literal["confirmada", "en_curso", "finalizada", "cancelada"]
MotivoCancelacion = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=250),
    AfterValidator(validar_texto_postgres),
]


class DatosReserva(BaseModel):
    cliente_titular_id: int = Field(gt=0)
    habitacion_id: int = Field(gt=0)
    fecha_entrada: date
    fecha_salida: date


class CancelacionReserva(BaseModel):
    motivo: MotivoCancelacion


class ReservaPublica(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    codigo_reserva: str
    cliente_titular_id: int
    habitacion_id: int
    fecha_entrada: date
    fecha_salida: date
    noches: int
    tarifa_aplicada: Decimal
    total_estimado: Decimal
    estado: EstadoReserva
    usuario_registro_id: int
    fecha_registro: datetime
    fecha_check_in: date | None = None
    fecha_check_out: date | None = None
    motivo_cancelacion: str | None = None
    usuario_cancelacion_id: int | None = None
    fecha_cancelacion: datetime | None = None

    @field_validator("fecha_registro", "fecha_cancelacion")
    @classmethod
    def normalizar_a_utc(cls, valor: datetime | None) -> datetime | None:
        if valor is None:
            return None
        return valor.astimezone(UTC) if valor.tzinfo is not None else valor.replace(tzinfo=UTC)
