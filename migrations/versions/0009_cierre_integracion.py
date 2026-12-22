"""Líneas de factura, numeración transaccional y fechas de estadía.

Revision ID: 0009
Revises: 0008
"""

import sqlalchemy as sa
from alembic import op

revision = "0009"
down_revision = "0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "linea_factura",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("factura_id", sa.Integer(), sa.ForeignKey("factura.id"), nullable=False),
        sa.Column("concepto", sa.String(250), nullable=False),
        sa.Column("cantidad", sa.Integer(), nullable=False),
        sa.Column("precio_unitario", sa.Numeric(12, 2), nullable=False),
        sa.CheckConstraint("cantidad > 0 AND precio_unitario >= 0", name="ck_linea_factura_importes"),
    )
    op.create_index("ix_linea_factura_factura_id", "linea_factura", ["factura_id"])
    op.execute("""
        INSERT INTO linea_factura (factura_id, concepto, cantidad, precio_unitario)
        SELECT f.id, 'Hospedaje',
               CASE WHEN f.subtotal = r.noches * r.tarifa_aplicada THEN r.noches ELSE 1 END,
               CASE WHEN f.subtotal = r.noches * r.tarifa_aplicada THEN r.tarifa_aplicada ELSE f.subtotal END
        FROM factura f JOIN reserva r ON f.reserva_id = r.id
    """)
    op.create_table(
        "numeracion_factura",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ultimo", sa.BigInteger(), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_numeracion_factura_unica"),
    )
    op.execute("""
        INSERT INTO numeracion_factura (id, ultimo)
        SELECT 1, COALESCE(MAX(SUBSTRING(numero FROM '^FAC-([0-9]+)$')::bigint), 0) FROM factura
    """)
    op.add_column("reserva", sa.Column("fecha_check_in", sa.Date(), nullable=True))
    op.add_column("reserva", sa.Column("fecha_check_out", sa.Date(), nullable=True))
    op.create_table(
        "estado_habitacion_historial",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("habitacion_id", sa.Integer(), sa.ForeignKey("habitacion.id"), nullable=False),
        sa.Column("desde", sa.Date(), nullable=True),
        sa.Column("estado", sa.String(20), nullable=False),
    )
    op.create_index("ix_estado_habitacion_historial_habitacion_id", "estado_habitacion_historial", ["habitacion_id"])
    # No había fechas de alta ni historial de estas habitaciones.
    op.execute("""
        INSERT INTO estado_habitacion_historial (habitacion_id, desde, estado)
        SELECT id, NULL, estado_operativo FROM habitacion
    """)


def downgrade() -> None:
    op.drop_index("ix_estado_habitacion_historial_habitacion_id", table_name="estado_habitacion_historial")
    op.drop_table("estado_habitacion_historial")
    op.drop_column("reserva", "fecha_check_out")
    op.drop_column("reserva", "fecha_check_in")
    op.execute("""
        SELECT setval('factura_numero_seq', GREATEST(ultimo, 1), ultimo > 0)
        FROM numeracion_factura WHERE id = 1
    """)
    op.drop_table("numeracion_factura")
    op.drop_index("ix_linea_factura_factura_id", table_name="linea_factura")
    op.drop_table("linea_factura")
