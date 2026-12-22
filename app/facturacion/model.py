from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, CheckConstraint, DateTime, ForeignKey, Numeric, String, UniqueConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.reservas.model import Reserva


class Factura(Base):
    __tablename__ = "factura"
    __table_args__ = (
        UniqueConstraint("numero", name="uq_factura_numero"),
        CheckConstraint("subtotal > 0 AND impuesto_porcentaje BETWEEN 0 AND 100", name="ck_factura_importes_base"),
        CheckConstraint("impuesto >= 0 AND total = subtotal + impuesto", name="ck_factura_total"),
        CheckConstraint("estado IN ('emitida', 'anulada')", name="ck_factura_estado"),
        Index("uq_factura_reserva_emitida", "reserva_id", unique=True, postgresql_where=text("estado = 'emitida'")),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String(20))
    reserva_id: Mapped[int] = mapped_column(ForeignKey("reserva.id"), index=True)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    impuesto_porcentaje: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    impuesto: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    saldo: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    moneda: Mapped[str] = mapped_column(String(3), ForeignKey("moneda.codigo"))
    estado: Mapped[str] = mapped_column(String(10), default="emitida")
    usuario_emision_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    fecha_emision: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    motivo_anulacion: Mapped[str | None] = mapped_column(String(250))
    usuario_anulacion_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    fecha_anulacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reserva: Mapped[Reserva] = relationship(lazy="selectin")
    lineas: Mapped[list["LineaFactura"]] = relationship(lazy="selectin", order_by="LineaFactura.id")

    @property
    def cliente_titular_id(self) -> int:
        return self.reserva.cliente_titular_id

    @property
    def habitacion_id(self) -> int:
        return self.reserva.habitacion_id

    @property
    def estado_pago(self) -> str:
        if self.saldo == 0:
            return "pagada"
        if self.saldo < self.total:
            return "parcial"
        return "pendiente"


class LineaFactura(Base):
    __tablename__ = "linea_factura"
    __table_args__ = (
        CheckConstraint("cantidad > 0 AND precio_unitario >= 0", name="ck_linea_factura_importes"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    factura_id: Mapped[int] = mapped_column(ForeignKey("factura.id"), index=True)
    concepto: Mapped[str] = mapped_column(String(250))
    cantidad: Mapped[int]
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(12, 2))

    @property
    def subtotal(self) -> Decimal:
        return self.cantidad * self.precio_unitario


class NumeracionFactura(Base):
    __tablename__ = "numeracion_factura"
    __table_args__ = (CheckConstraint("id = 1", name="ck_numeracion_factura_unica"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    ultimo: Mapped[int] = mapped_column(BigInteger)


class Pago(Base):
    __tablename__ = "pago"
    __table_args__ = (
        UniqueConstraint("forma_pago", "referencia", name="uq_pago_referencia"),
        CheckConstraint("importe > 0", name="ck_pago_importe"),
        CheckConstraint("estado IN ('vigente', 'anulado')", name="ck_pago_estado"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    factura_id: Mapped[int] = mapped_column(ForeignKey("factura.id"), index=True)
    forma_pago: Mapped[str] = mapped_column(String(20))
    referencia: Mapped[str | None] = mapped_column(String(100))
    importe: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    estado: Mapped[str] = mapped_column(String(10), default="vigente")
    usuario_registro_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    motivo_anulacion: Mapped[str | None] = mapped_column(String(250))
    usuario_anulacion_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    fecha_anulacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

