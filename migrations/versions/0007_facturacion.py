"""Facturas, pagos e ingresos asociados a pagos.

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE factura_numero_seq START WITH 1")
    op.create_table(
        "factura",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("numero", sa.String(20), nullable=False),
        sa.Column("reserva_id", sa.Integer(), sa.ForeignKey("reserva.id"), nullable=False),
        sa.Column("subtotal", sa.Numeric(12, 2), nullable=False),
        sa.Column("impuesto_porcentaje", sa.Numeric(5, 2), nullable=False),
        sa.Column("impuesto", sa.Numeric(12, 2), nullable=False),
        sa.Column("total", sa.Numeric(12, 2), nullable=False),
        sa.Column("saldo", sa.Numeric(12, 2), nullable=False),
        sa.Column("moneda", sa.String(3), sa.ForeignKey("moneda.codigo"), nullable=False),
        sa.Column("estado", sa.String(10), nullable=False),
        sa.Column("usuario_emision_id", sa.Integer(), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("fecha_emision", sa.DateTime(timezone=True), nullable=False),
        sa.Column("motivo_anulacion", sa.String(250)),
        sa.Column("usuario_anulacion_id", sa.Integer(), sa.ForeignKey("usuario.id")),
        sa.Column("fecha_anulacion", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("numero", name="uq_factura_numero"),
        sa.CheckConstraint("subtotal > 0 AND impuesto_porcentaje BETWEEN 0 AND 100", name="ck_factura_importes_base"),
        sa.CheckConstraint("impuesto >= 0 AND total = subtotal + impuesto", name="ck_factura_total"),
        sa.CheckConstraint("estado IN ('emitida', 'anulada')", name="ck_factura_estado"),
    )
    op.create_index("ix_factura_reserva_id", "factura", ["reserva_id"])
    op.create_index("uq_factura_reserva_emitida", "factura", ["reserva_id"], unique=True, postgresql_where=sa.text("estado = 'emitida'"))
    op.create_table(
        "pago",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("factura_id", sa.Integer(), sa.ForeignKey("factura.id"), nullable=False),
        sa.Column("forma_pago", sa.String(20), nullable=False),
        sa.Column("referencia", sa.String(100)),
        sa.Column("importe", sa.Numeric(12, 2), nullable=False),
        sa.Column("estado", sa.String(10), nullable=False),
        sa.Column("usuario_registro_id", sa.Integer(), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("fecha_registro", sa.DateTime(timezone=True), nullable=False),
        sa.Column("motivo_anulacion", sa.String(250)),
        sa.Column("usuario_anulacion_id", sa.Integer(), sa.ForeignKey("usuario.id")),
        sa.Column("fecha_anulacion", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("forma_pago", "referencia", name="uq_pago_referencia"),
        sa.CheckConstraint("importe > 0", name="ck_pago_importe"),
        sa.CheckConstraint("estado IN ('vigente', 'anulado')", name="ck_pago_estado"),
    )
    op.create_index("ix_pago_factura_id", "pago", ["factura_id"])
    op.create_table(
        "movimiento_pago",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("pago_id", sa.Integer(), sa.ForeignKey("pago.id"), nullable=False),
        sa.Column("cuenta_id", sa.Integer(), sa.ForeignKey("cuenta_contable.id"), nullable=False),
        sa.Column("tipo", sa.String(10), nullable=False),
        sa.Column("importe", sa.Numeric(12, 2), nullable=False),
        sa.Column("fecha", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("pago_id", "tipo", name="uq_movimiento_pago_tipo"),
    )
    op.create_index("ix_movimiento_pago_pago_id", "movimiento_pago", ["pago_id"])


def downgrade() -> None:
    op.drop_index("ix_movimiento_pago_pago_id", table_name="movimiento_pago")
    op.drop_table("movimiento_pago")
    op.drop_index("ix_pago_factura_id", table_name="pago")
    op.drop_table("pago")
    op.drop_index("uq_factura_reserva_emitida", table_name="factura")
    op.drop_index("ix_factura_reserva_id", table_name="factura")
    op.drop_table("factura")
    op.execute("DROP SEQUENCE factura_numero_seq")
