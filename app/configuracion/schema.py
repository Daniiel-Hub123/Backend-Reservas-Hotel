from decimal import Decimal
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, SecretStr, StringConstraints, field_validator
from pydantic_core import PydanticCustomError


def validar_texto_postgres(valor: object) -> object:
    if isinstance(valor, str) and "\x00" in valor:
        raise PydanticCustomError("texto_con_nulo", "Quita los caracteres nulos del texto.")
    return valor


TextoPostgres = Annotated[str, BeforeValidator(validar_texto_postgres)]
NombreUsuario = Annotated[
    TextoPostgres, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)
]
CodigoPerfil = Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=25)]


class Credenciales(BaseModel):
    nombre_usuario: NombreUsuario
    contrasena: SecretStr = Field(min_length=1, max_length=128)


class UsuarioNuevo(Credenciales):
    nombre_completo: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    contrasena: SecretStr = Field(min_length=8, max_length=128)
    perfil_codigo: CodigoPerfil
    activo: bool


class UsuarioPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nombre_completo: str
    nombre_usuario: str
    perfil_codigo: str
    activo: bool


class PerfilPublico(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    codigo: str
    nombre: str


class CambioPerfil(BaseModel):
    perfil_codigo: CodigoPerfil


class CambioEstado(BaseModel):
    activo: bool


class TokenSesion(BaseModel):
    token: str
    tipo: str = "bearer"


ClasificacionCuenta = Literal["activo", "pasivo", "patrimonio", "ingreso", "gasto"]
HoraHotel = Annotated[str, StringConstraints(pattern=r"^(?:[01][0-9]|2[0-3]):[0-5][0-9]$")]


class DatosCuenta(BaseModel):
    codigo: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, to_upper=True, min_length=1, max_length=25)]
    nombre: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    clasificacion: ClasificacionCuenta
    activo: bool


class CuentaPublica(DatosCuenta):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tiene_movimientos: bool


class DatosParametros(BaseModel):
    nombre_comercial: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    direccion: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    telefono: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=35)]
    moneda: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, to_upper=True, min_length=3, max_length=3)]
    zona_horaria: Annotated[TextoPostgres, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    hora_entrada: HoraHotel
    hora_salida: HoraHotel
    impuesto: Decimal = Field(ge=0, le=100, max_digits=5, decimal_places=2)
    cuenta_hospedaje_id: int = Field(gt=0)

    @field_validator("zona_horaria")
    @classmethod
    def validar_zona_horaria(cls, valor: str) -> str:
        try:
            ZoneInfo(valor)
        except (ZoneInfoNotFoundError, ValueError):
            raise PydanticCustomError("zona_horaria_invalida", "Usa una zona horaria como America/Guayaquil.") from None
        return valor


class ParametrosPublicos(DatosParametros):
    model_config = ConfigDict(from_attributes=True)

    tiene_operaciones_monetarias: bool
