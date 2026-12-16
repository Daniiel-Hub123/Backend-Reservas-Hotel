from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

NombreUsuario = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)]
CodigoPerfil = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=25)]


class Credenciales(BaseModel):
    nombre_usuario: NombreUsuario
    contrasena: SecretStr = Field(min_length=1, max_length=128)


class UsuarioNuevo(Credenciales):
    nombre_completo: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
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
