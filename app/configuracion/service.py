from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe

from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.configuracion import repository
from app.configuracion.model import ADMINISTRADOR, Perfil, Sesion, Usuario
from app.configuracion.schema import Credenciales, UsuarioNuevo

INACTIVIDAD_MAXIMA = timedelta(minutes=15)
HASH_CLAVES = PasswordHash.recommended()
HASH_COMPARACION = HASH_CLAVES.hash("comparacion-cuenta-inexistente")


class AccesoNoAutorizado(Exception):
    pass


class RecursoInexistente(Exception):
    pass


class Conflicto(Exception):
    pass


def iniciar_sesion(db: Session, datos: Credenciales) -> str:
    usuario = repository.buscar_por_nombre(db, datos.nombre_usuario)
    clave_hash = usuario.clave_hash if usuario else HASH_COMPARACION
    clave_valida = HASH_CLAVES.verify(datos.contrasena.get_secret_value(), clave_hash)
    if usuario is None or not clave_valida:
        raise AccesoNoAutorizado()

    usuario = repository.bloquear_usuario(db, usuario.id)
    if usuario is None or not usuario.activo:
        raise AccesoNoAutorizado()

    token = token_urlsafe(32)
    db.add(Sesion(
        token_hash=hash_token(token),
        usuario_id=usuario.id,
        ultima_actividad=datetime.now(UTC),
    ))
    db.commit()
    return token


def validar_sesion(db: Session, token: str) -> Usuario:
    sesion = repository.bloquear_sesion(db, hash_token(token))
    if sesion is None:
        raise AccesoNoAutorizado()

    usuario = repository.buscar_usuario(db, sesion.usuario_id)
    ahora = datetime.now(UTC)
    if usuario is None or not usuario.activo or ahora - sesion.ultima_actividad >= INACTIVIDAD_MAXIMA:
        db.delete(sesion)
        db.commit()
        raise AccesoNoAutorizado()

    sesion.ultima_actividad = ahora
    db.commit()
    return usuario


def hash_token(token: str) -> str:
    return sha256(token.encode()).hexdigest()


def registrar_usuario(db: Session, datos: UsuarioNuevo) -> Usuario:
    comprobar_perfil(db, datos.perfil_codigo)
    if repository.buscar_por_nombre(db, datos.nombre_usuario) is not None:
        raise Conflicto("El nombre de usuario ya está registrado.")

    usuario = Usuario(
        nombre_completo=datos.nombre_completo,
        nombre_usuario=datos.nombre_usuario,
        clave_hash=HASH_CLAVES.hash(datos.contrasena.get_secret_value()),
        perfil_codigo=datos.perfil_codigo,
        activo=datos.activo,
    )
    db.add(usuario)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "uq_usuario_nombre_usuario":
            raise Conflicto("El nombre de usuario ya está registrado.") from error
        raise
    return usuario


def crear_administrador_inicial(db: Session, datos: UsuarioNuevo) -> Usuario:
    repository.bloquear_perfil_administrador(db)
    if repository.contar_administradores_activos(db):
        raise Conflicto("Ya hay un administrador activo. Usa su sesión para crear otros usuarios.")
    return registrar_usuario(db, datos)


def cambiar_perfil(db: Session, usuario_id: int, perfil_codigo: str) -> Usuario:
    comprobar_perfil(db, perfil_codigo)
    repository.bloquear_perfil_administrador(db)
    usuario = obtener_usuario_bloqueado(db, usuario_id)
    if perfil_codigo != ADMINISTRADOR:
        proteger_ultimo_administrador(db, usuario)
    usuario.perfil_codigo = perfil_codigo
    db.commit()
    return usuario


def cambiar_estado(db: Session, usuario_id: int, activo: bool) -> Usuario:
    repository.bloquear_perfil_administrador(db)
    usuario = obtener_usuario_bloqueado(db, usuario_id)
    if not activo:
        proteger_ultimo_administrador(db, usuario)
        repository.cerrar_sesiones_del_usuario(db, usuario.id)
    usuario.activo = activo
    db.commit()
    return usuario


def comprobar_perfil(db: Session, perfil_codigo: str) -> None:
    if db.get(Perfil, perfil_codigo) is None:
        raise RecursoInexistente("El perfil indicado no existe.")


def obtener_usuario_bloqueado(db: Session, usuario_id: int) -> Usuario:
    usuario = repository.bloquear_usuario(db, usuario_id)
    if usuario is None:
        raise RecursoInexistente("El usuario indicado no existe.")
    return usuario


def proteger_ultimo_administrador(db: Session, usuario: Usuario) -> None:
    if usuario.activo and usuario.perfil_codigo == ADMINISTRADOR and repository.contar_administradores_activos(db) <= 1:
        raise Conflicto("Debe quedar al menos un administrador activo.")
