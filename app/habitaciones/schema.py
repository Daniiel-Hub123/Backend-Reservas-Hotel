from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.configuracion.schema import validar_texto_postgres
from app.habitaciones.model import HABILITADA

EstadoHabitacion = Literal["habilitada", "mantenimiento", "fuera_de_servicio"]
NumeroHabitacion = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=20),
    AfterValidator(validar_texto_postgres),
]
TipoHabitacion = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=50),
    AfterValidator(validar_texto_postgres),
]


class DatosHabitacion(BaseModel):
    numero: NumeroHabitacion
    tipo: TipoHabitacion
    capacidad_maxima: int = Field(gt=0)
    tarifa_noche: Decimal = Field(gt=0, max_digits=10, decimal_places=2)
    estado_operativo: EstadoHabitacion = HABILITADA


class CambioEstadoHabitacion(BaseModel):
    estado_operativo: EstadoHabitacion


class HabitacionPublica(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    numero: str
    tipo: str
    capacidad_maxima: int
    tarifa_noche: Decimal
    estado_operativo: EstadoHabitacion


class DisponibilidadRespuesta(BaseModel):
    fecha_entrada: date
    fecha_salida: date
    noches: int
    hora_entrada: str
    hora_salida: str
    mensaje: str | None = None
    habitaciones: list[HabitacionPublica]
