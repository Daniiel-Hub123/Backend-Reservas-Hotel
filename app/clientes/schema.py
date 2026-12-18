from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class ClienteCreate(BaseModel):
    tipo_documento: str = Field(..., min_length=2, max_length=20)
    numero_documento: str = Field(..., min_length=5, max_length=30)
    nombre_completo: str = Field(..., min_length=2, max_length=150)
    correo: Optional[str] = Field(default=None, max_length=120)
    telefono: Optional[str] = Field(default=None, max_length=30)


class ClienteUpdate(BaseModel):
    nombre_completo: Optional[str] = Field(default=None, min_length=2, max_length=150)
    correo: Optional[str] = Field(default=None, max_length=120)
    telefono: Optional[str] = Field(default=None, max_length=30)


class ClienteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo_documento: str
    numero_documento: str
    nombre_completo: str
    correo: Optional[str]
    telefono: Optional[str]
    creado_en: datetime