from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.configuracion import repository, service
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, CuentaContable, ParametrosHotel, Perfil, Usuario
from app.configuracion.schema import (
    CambioEstado, CambioPerfil, Credenciales, CuentaPublica, DatosCuenta, DatosParametros,
    ParametrosPublicos, PerfilPublico, TokenSesion, UsuarioNuevo, UsuarioPublico,
)
from app.database import get_session

router = APIRouter(prefix="/api/v1", tags=["Configuración"])
BaseDatos = Annotated[Session, Depends(get_session)]
seguridad = HTTPBearer(auto_error=False)

ACCESO = {401: {"description": "Sesión inválida o expirada."}}
ADMIN = {**ACCESO, 403: {"description": "El perfil carece de permiso."}}
CAMBIO_USUARIO = {
    **ADMIN,
    404: {"description": "Usuario o perfil inexistente."},
    409: {"description": "La operación incumple una regla de usuarios."},
}
CAMBIO_CONFIGURACION = {
    **ADMIN,
    404: {"description": "El recurso indicado aún no existe."},
    409: {"description": "Los datos entran en conflicto con la configuración o el historial."},
}


def usuario_actual(
    db: BaseDatos, credencial: Annotated[HTTPAuthorizationCredentials | None, Depends(seguridad)]
) -> Usuario:
    if credencial is None:
        raise service.AccesoNoAutorizado()
    return service.validar_sesion(db, credencial.credentials)


def requerir_perfiles(*perfiles: str):
    def verificar(usuario: Annotated[Usuario, Depends(usuario_actual)]) -> Usuario:
        if usuario.perfil_codigo not in perfiles:
            raise HTTPException(403, "Tu perfil no tiene permiso para esta operación.")
        return usuario

    return verificar


solo_administrador = Depends(requerir_perfiles(ADMINISTRADOR))
consulta_contable = Depends(requerir_perfiles(ADMINISTRADOR, CONTABILIDAD))


@router.post("/auth/login", responses={401: {"description": "Acceso no autorizado."}})
def login(datos: Credenciales, db: BaseDatos) -> TokenSesion:
    return TokenSesion(token=service.iniciar_sesion(db, datos))


@router.get("/auth/me", response_model=UsuarioPublico, responses=ACCESO)
def consultar_usuario_actual(usuario: Annotated[Usuario, Depends(usuario_actual)]) -> Usuario:
    return usuario


@router.get("/perfiles", response_model=list[PerfilPublico], dependencies=[solo_administrador], responses=ADMIN)
def consultar_perfiles(db: BaseDatos) -> list[Perfil]:
    return repository.listar_perfiles(db)


@router.post(
    "/usuarios", response_model=UsuarioPublico, status_code=201,
    dependencies=[solo_administrador], responses=CAMBIO_USUARIO,
)
def registrar_usuario(datos: UsuarioNuevo, db: BaseDatos) -> Usuario:
    return service.registrar_usuario(db, datos)


@router.patch(
    "/usuarios/{usuario_id}/perfil", response_model=UsuarioPublico,
    dependencies=[solo_administrador], responses=CAMBIO_USUARIO,
)
def cambiar_perfil(usuario_id: int, datos: CambioPerfil, db: BaseDatos) -> Usuario:
    return service.cambiar_perfil(db, usuario_id, datos.perfil_codigo)


@router.patch(
    "/usuarios/{usuario_id}/estado", response_model=UsuarioPublico,
    dependencies=[solo_administrador], responses=CAMBIO_USUARIO,
)
def cambiar_estado(usuario_id: int, datos: CambioEstado, db: BaseDatos) -> Usuario:
    return service.cambiar_estado(db, usuario_id, datos.activo)


@router.get("/cuentas-contables", response_model=list[CuentaPublica], dependencies=[consulta_contable], responses=ADMIN)
def consultar_cuentas(db: BaseDatos) -> list[CuentaContable]:
    return repository.listar_cuentas(db)


@router.post(
    "/cuentas-contables", response_model=CuentaPublica, status_code=201,
    dependencies=[solo_administrador], responses=CAMBIO_CONFIGURACION,
)
def registrar_cuenta(datos: DatosCuenta, db: BaseDatos) -> CuentaContable:
    return service.registrar_cuenta(db, datos)


@router.put(
    "/cuentas-contables/{cuenta_id}", response_model=CuentaPublica,
    dependencies=[solo_administrador], responses=CAMBIO_CONFIGURACION,
)
def actualizar_cuenta(cuenta_id: int, datos: DatosCuenta, db: BaseDatos) -> CuentaContable:
    return service.actualizar_cuenta(db, cuenta_id, datos)


@router.get(
    "/parametros-hotel", response_model=ParametrosPublicos,
    dependencies=[solo_administrador], responses=CAMBIO_CONFIGURACION,
)
def consultar_parametros(db: BaseDatos) -> ParametrosHotel:
    return service.consultar_parametros(db)


@router.put(
    "/parametros-hotel", response_model=ParametrosPublicos,
    dependencies=[solo_administrador], responses=CAMBIO_CONFIGURACION,
)
def actualizar_parametros(datos: DatosParametros, db: BaseDatos) -> ParametrosHotel:
    return service.actualizar_parametros(db, datos)
