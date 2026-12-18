from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.configuracion.schema import TextoPostgres


class HuespedCreate(BaseModel):
    reserva_id: int = Field(gt=0)
    cliente_id: int | None = Field(default=None, gt=0)
    nombre_completo: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=2, max_length=150)]
    documento: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=5, max_length=30)]
    nacionalidad: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    es_titular: bool = False


class HuespedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reserva_id: int
    cliente_id: int | None
    nombre_completo: str
    documento: str
    nacionalidad: str | None
    es_titular: bool
