from datetime import UTC, datetime, timedelta
from hashlib import sha256
from secrets import token_urlsafe

from pwdlib import PasswordHash
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.configuracion import repository
from app.configuracion.model import ADMINISTRADOR, CuentaContable, Moneda, ParametrosHotel, Perfil, Sesion, Usuario
from app.configuracion.schema import Credenciales, DatosCuenta, DatosParametros, UsuarioNuevo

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


def registrar_cuenta(db: Session, datos: DatosCuenta) -> CuentaContable:
    cuenta = CuentaContable(**datos.model_dump())
    db.add(cuenta)
    guardar_cuenta(db)
    return cuenta


def actualizar_cuenta(db: Session, cuenta_id: int, datos: DatosCuenta) -> CuentaContable:
    cuenta = obtener_cuenta_bloqueada(db, cuenta_id)
    cambia_identidad = cuenta.codigo != datos.codigo or cuenta.clasificacion != datos.clasificacion
    if cuenta.tiene_movimientos and cambia_identidad:
        raise Conflicto("Una cuenta con movimientos conserva su código y clasificación.")

    cuenta.codigo = datos.codigo
    cuenta.nombre = datos.nombre
    cuenta.clasificacion = datos.clasificacion
    cuenta.activo = datos.activo
    guardar_cuenta(db)
    return cuenta


def guardar_cuenta(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        if error.orig.diag.constraint_name == "uq_cuenta_contable_codigo":
            raise Conflicto("El código de cuenta ya está registrado.") from error
        raise


def obtener_cuenta_bloqueada(db: Session, cuenta_id: int) -> CuentaContable:
    cuenta = repository.bloquear_cuenta(db, cuenta_id)
    if cuenta is None:
        raise RecursoInexistente("La cuenta contable indicada no existe.")
    return cuenta


def consultar_parametros(db: Session, *, bloquear: bool = False) -> ParametrosHotel:
    parametros = repository.obtener_parametros(db, bloquear=bloquear)
    if parametros is None or parametros.nombre_comercial is None:
        raise RecursoInexistente("Completa primero los parámetros del hotel.")
    return parametros


def actualizar_parametros(db: Session, datos: DatosParametros) -> ParametrosHotel:
    # Se bloquea la fila del hotel antes de elegir la cuenta, también en los cobros.
    parametros = repository.obtener_parametros(db, bloquear=True)
    if parametros is None:
        raise RecursoInexistente("Aplica las migraciones para inicializar los parámetros.")
    if parametros.tiene_operaciones_monetarias and parametros.moneda != datos.moneda:
        raise Conflicto("La moneda queda fija cuando existen operaciones monetarias.")
    if db.get(Moneda, datos.moneda) is None:
        raise RecursoInexistente("La moneda indicada no está en el catálogo.")
    cuenta = obtener_cuenta_bloqueada(db, datos.cuenta_hospedaje_id)
    validar_cuenta_activa(cuenta, "ingreso")

    for campo, valor in datos.model_dump().items():
        setattr(parametros, campo, valor)
    db.commit()
    return parametros


def validar_cuenta_activa(cuenta: CuentaContable, clasificacion: str) -> None:
    if not cuenta.activo or cuenta.clasificacion != clasificacion:
        raise Conflicto(f"Selecciona una cuenta activa de tipo {clasificacion}.")


def preparar_operacion_monetaria(db: Session) -> ParametrosHotel:
    """Usar la misma sesión y transacción en la que se guarda la operación."""
    parametros = consultar_parametros(db, bloquear=True)
    parametros.tiene_operaciones_monetarias = True
    return parametros


def preparar_cuenta_para_movimiento(
    db: Session, clasificacion: str, cuenta_id: int | None = None
) -> CuentaContable:
    """Conservar el uso de la cuenta en la misma transacción del nuevo movimiento."""
    parametros = consultar_parametros(db, bloquear=True)
    cuenta_id = cuenta_id if cuenta_id is not None else parametros.cuenta_hospedaje_id
    if cuenta_id is None:
        raise RecursoInexistente("Configura una cuenta de ingreso para hospedaje.")
    cuenta = obtener_cuenta_bloqueada(db, cuenta_id)
    validar_cuenta_activa(cuenta, clasificacion)
    parametros.tiene_operaciones_monetarias = True
    cuenta.tiene_movimientos = True
    return cuenta
