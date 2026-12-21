from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

INGRESO = "ingreso"
GASTO = "gasto"
REVERSO = "reverso"
TIPOS_MOVIMIENTO = (INGRESO, GASTO, REVERSO)


class Movimiento(Base):
    """Asiento económico inmutable. Una corrección se hace con otro movimiento (reverso)."""

    __tablename__ = "movimiento"
    __table_args__ = (
        CheckConstraint("tipo IN ('ingreso', 'gasto', 'reverso')", name="ck_movimiento_tipo"),
        # Ingresos y gastos son positivos; el reverso lleva el signo contrario (RF-MOV-03).
        CheckConstraint(
            "(tipo = 'reverso' AND importe < 0) OR (tipo <> 'reverso' AND importe > 0)",
            name="ck_movimiento_importe_signo",
        ),
        CheckConstraint(
            "(tipo = 'reverso') = (movimiento_original_id IS NOT NULL)", name="ck_movimiento_reverso_original"
        ),
        CheckConstraint("tipo <> 'reverso' OR motivo IS NOT NULL", name="ck_movimiento_reverso_motivo"),
        CheckConstraint(
            "tipo <> 'gasto' OR (proveedor IS NOT NULL AND comprobante IS NOT NULL)",
            name="ck_movimiento_gasto_comprobante",
        ),
        CheckConstraint("tipo <> 'ingreso' OR pago_id IS NOT NULL", name="ck_movimiento_ingreso_pago"),
        # Un movimiento se reversa una sola vez; un pago genera un único ingreso.
        UniqueConstraint("movimiento_original_id", name="uq_movimiento_original"),
        UniqueConstraint("proveedor", "comprobante", name="uq_movimiento_proveedor_comprobante"),
        Index("uq_movimiento_ingreso_pago", "pago_id", unique=True, postgresql_where=text("tipo = 'ingreso'")),
        Index("ix_movimiento_fecha_id", "fecha", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tipo: Mapped[str] = mapped_column(String(10))
    fecha: Mapped[date] = mapped_column(Date)
    concepto: Mapped[str] = mapped_column(String(250))
    referencia: Mapped[str] = mapped_column(String(100))
    importe: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    cuenta_id: Mapped[int] = mapped_column(ForeignKey("cuenta_contable.id"), index=True)
    pago_id: Mapped[int | None] = mapped_column(ForeignKey("pago.id"), index=True)
    factura_id: Mapped[int | None] = mapped_column(ForeignKey("factura.id"))
    reserva_id: Mapped[int | None] = mapped_column(ForeignKey("reserva.id"))
    proveedor: Mapped[str | None] = mapped_column(String(120))
    comprobante: Mapped[str | None] = mapped_column(String(50))
    movimiento_original_id: Mapped[int | None] = mapped_column(ForeignKey("movimiento.id"))
    motivo: Mapped[str | None] = mapped_column(String(250))
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    registrado_en: Mapped[datetime] = mapped_column(DateTime(timezone=True))
