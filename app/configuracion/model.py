from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, String, UniqueConstraint, false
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


class CuentaContable(Base):
    __tablename__ = "cuenta_contable"
    __table_args__ = (
        UniqueConstraint("codigo", name="uq_cuenta_contable_codigo"),
        CheckConstraint(
            "clasificacion IN ('activo', 'pasivo', 'patrimonio', 'ingreso', 'gasto')",
            name="ck_cuenta_contable_clasificacion",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(25))
    nombre: Mapped[str] = mapped_column(String(120))
    clasificacion: Mapped[str] = mapped_column(String(12))
    activo: Mapped[bool]
    tiene_movimientos: Mapped[bool] = mapped_column(server_default=false())


class Moneda(Base):
    __tablename__ = "moneda"

    codigo: Mapped[str] = mapped_column(String(3), primary_key=True)
    nombre: Mapped[str] = mapped_column(String(70))


class ParametrosHotel(Base):
    __tablename__ = "parametros_hotel"
    __table_args__ = (
        CheckConstraint("id = 1", name="ck_parametros_hotel_unico"),
        CheckConstraint("impuesto BETWEEN 0 AND 100", name="ck_parametros_hotel_impuesto"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nombre_comercial: Mapped[str | None] = mapped_column(String(120))
    direccion: Mapped[str | None] = mapped_column(String(200))
    telefono: Mapped[str | None] = mapped_column(String(35))
    moneda: Mapped[str | None] = mapped_column(String(3), ForeignKey("moneda.codigo"))
    zona_horaria: Mapped[str | None] = mapped_column(String(80))
    hora_entrada: Mapped[str | None] = mapped_column(String(5))
    hora_salida: Mapped[str | None] = mapped_column(String(5))
    impuesto: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    cuenta_hospedaje_id: Mapped[int | None] = mapped_column(ForeignKey("cuenta_contable.id"))
    tiene_operaciones_monetarias: Mapped[bool] = mapped_column(server_default=false())
