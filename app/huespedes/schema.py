from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class HuespedCreate(BaseModel):
    reserva_id: int = Field(..., gt=0)
    cliente_id: Optional[int] = Field(default=None, gt=0)
    nombre_completo: str = Field(..., min_length=2, max_length=150)
    documento: str = Field(..., min_length=5, max_length=30)
    es_titular: bool = False


class HuespedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    reserva_id: int
    cliente_id: Optional[int]
    nombre_completo: str
    documento: str
    es_titular: bool