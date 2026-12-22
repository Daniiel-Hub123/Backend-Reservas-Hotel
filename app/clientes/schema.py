from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.configuracion.schema import TextoPostgres
from app.reservas.schema import ReservaPublica

NombreCliente = Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=2, max_length=150)]
Documento = Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=5, max_length=30)]
Telefono = Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
Correo = Annotated[TextoPostgres, Field(max_length=120, pattern=r"^[^\s@]+@[^\s@]+$")]
Direccion = Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, max_length=200)]


class ClienteCreate(BaseModel):
    tipo_documento: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=2, max_length=20)]
    numero_documento: Documento
    nombre_completo: NombreCliente
    telefono: Telefono
    correo: Correo | None = None
    direccion: Direccion | None = None


class ClienteUpdate(BaseModel):
    nombre_completo: NombreCliente | None = None
    numero_documento: Documento | None = None
    correo: Correo | None = None
    telefono: Telefono | None = None
    direccion: Direccion | None = None


class ClienteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo_documento: str
    numero_documento: str
    nombre_completo: str
    correo: str | None
    telefono: str | None
    direccion: str | None
    creado_en: datetime


class ReservaEnHistorial(ReservaPublica):
    habitacion: str
    estado_facturacion: Literal["sin_facturar", "emitida", "anulada"]


class HistorialCliente(BaseModel):
    reservas: list[ReservaEnHistorial]
    mensaje: str | None = None
