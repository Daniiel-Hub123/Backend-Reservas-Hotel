from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

ADMINISTRADOR = "administrador"
RECEPCIONISTA = "recepcionista"
CONTABILIDAD = "contabilidad"


class Perfil(Base):
    __tablename__ = "perfil"

    codigo: Mapped[str] = mapped_column(String(25), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(70))


class Usuario(Base):
    __tablename__ = "usuario"
    __table_args__ = (UniqueConstraint("nombre_usuario", name="uq_usuario_nombre_usuario"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre_completo: Mapped[str] = mapped_column(String(120))
    nombre_usuario: Mapped[str] = mapped_column(String(40))
    clave_hash: Mapped[str] = mapped_column(String(255))
    perfil_codigo: Mapped[str] = mapped_column(String(25), ForeignKey("perfil.codigo"))
    activo: Mapped[bool]


class Sesion(Base):
    __tablename__ = "sesion"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"), index=True)
    ultima_actividad: Mapped[datetime] = mapped_column(DateTime(timezone=True))
