"""Crear la tabla de reservas y la secuencia de códigos únicos."""

from alembic import op
import sqlalchemy as sa

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text("CREATE SEQUENCE reserva_codigo_seq START 1"))
    op.create_table(
        "reserva",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("codigo_reserva", sa.String(20), nullable=False),
        sa.Column("cliente_titular_id", sa.Integer(), nullable=False),
        sa.Column("habitacion_id", sa.Integer(), sa.ForeignKey("habitacion.id"), nullable=False),
        sa.Column("fecha_entrada", sa.Date(), nullable=False),
        sa.Column("fecha_salida", sa.Date(), nullable=False),
        sa.Column("noches", sa.Integer(), nullable=False),
        sa.Column("tarifa_aplicada", sa.Numeric(10, 2), nullable=False),
        sa.Column("total_estimado", sa.Numeric(12, 2), nullable=False),
        sa.Column("estado", sa.String(20), nullable=False),
        sa.Column("usuario_registro_id", sa.Integer(), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("fecha_registro", sa.DateTime(timezone=True), nullable=False),
        sa.Column("motivo_cancelacion", sa.String(250)),
        sa.Column("usuario_cancelacion_id", sa.Integer(), sa.ForeignKey("usuario.id")),
        sa.Column("fecha_cancelacion", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("codigo_reserva", name="uq_reserva_codigo_reserva"),
        sa.CheckConstraint("cliente_titular_id > 0", name="ck_reserva_cliente_titular_id"),
        sa.CheckConstraint("fecha_salida > fecha_entrada", name="ck_reserva_fechas"),
        sa.CheckConstraint("noches > 0", name="ck_reserva_noches"),
        sa.CheckConstraint("tarifa_aplicada > 0", name="ck_reserva_tarifa_aplicada"),
        sa.CheckConstraint("total_estimado > 0", name="ck_reserva_total_estimado"),
        sa.CheckConstraint(
            "estado IN ('confirmada', 'en_curso', 'finalizada', 'cancelada')",
            name="ck_reserva_estado",
        ),
    )
    op.create_index("ix_reserva_cliente_titular_id", "reserva", ["cliente_titular_id"])
    op.create_index("ix_reserva_habitacion_id", "reserva", ["habitacion_id"])
    op.create_index("ix_reserva_estado", "reserva", ["estado"])
    op.create_index(
        "ix_reserva_habitacion_estado_fechas",
        "reserva",
        ["habitacion_id", "estado", "fecha_entrada", "fecha_salida"],
    )


def downgrade() -> None:
    op.drop_index("ix_reserva_habitacion_estado_fechas", table_name="reserva")
    op.drop_index("ix_reserva_estado", table_name="reserva")
    op.drop_index("ix_reserva_habitacion_id", table_name="reserva")
    op.drop_index("ix_reserva_cliente_titular_id", table_name="reserva")
    op.drop_table("reserva")
    op.execute(sa.text("DROP SEQUENCE IF EXISTS reserva_codigo_seq"))
