from typing import Literal

from pydantic import BaseModel


class HealthStatus(BaseModel):
    estado: Literal["disponible", "no_disponible"]
