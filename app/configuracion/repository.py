from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.configuracion.model import ADMINISTRADOR, CuentaContable, ParametrosHotel, Perfil, Sesion, Usuario


def buscar_usuario(db: Session, usuario_id: int) -> Usuario | None:
    return db.get(Usuario, usuario_id)


def buscar_por_nombre(db: Session, nombre_usuario: str) -> Usuario | None:
    return db.scalar(select(Usuario).where(Usuario.nombre_usuario == nombre_usuario))


def bloquear_usuario(db: Session, usuario_id: int) -> Usuario | None:
    return db.get(Usuario, usuario_id, populate_existing=True, with_for_update=True)


def listar_perfiles(db: Session) -> list[Perfil]:
    return list(db.scalars(select(Perfil).order_by(Perfil.codigo)))


def bloquear_perfil_administrador(db: Session) -> None:
    db.scalar(select(Perfil).where(Perfil.codigo == ADMINISTRADOR).with_for_update())


def contar_administradores_activos(db: Session) -> int:
    consulta = select(func.count()).select_from(Usuario).where(
        Usuario.perfil_codigo == ADMINISTRADOR, Usuario.activo.is_(True)
    )
    return db.scalar(consulta) or 0


def bloquear_sesion(db: Session, token_hash: str) -> Sesion | None:
    return db.get(Sesion, token_hash, with_for_update=True)


def cerrar_sesiones_del_usuario(db: Session, usuario_id: int) -> None:
    db.execute(delete(Sesion).where(Sesion.usuario_id == usuario_id))


def listar_cuentas(db: Session) -> list[CuentaContable]:
    return list(db.scalars(select(CuentaContable).order_by(CuentaContable.codigo)))


def bloquear_cuenta(db: Session, cuenta_id: int) -> CuentaContable | None:
    return db.get(CuentaContable, cuenta_id, populate_existing=True, with_for_update=True)


def obtener_parametros(db: Session, *, bloquear: bool = False) -> ParametrosHotel | None:
    return db.get(ParametrosHotel, 1, populate_existing=bloquear, with_for_update=bloquear)
