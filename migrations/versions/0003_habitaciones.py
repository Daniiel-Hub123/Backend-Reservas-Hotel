"""Crear el catálogo de habitaciones del hotel."""

from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "habitacion",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("numero", sa.String(20), nullable=False),
        sa.Column("tipo", sa.String(50), nullable=False),
        sa.Column("capacidad_maxima", sa.Integer(), nullable=False),
        sa.Column("tarifa_noche", sa.Numeric(10, 2), nullable=False),
        sa.Column("estado_operativo", sa.String(20), nullable=False),
        sa.UniqueConstraint("numero", name="uq_habitacion_numero"),
        sa.CheckConstraint("capacidad_maxima > 0", name="ck_habitacion_capacidad_maxima"),
        sa.CheckConstraint("tarifa_noche > 0", name="ck_habitacion_tarifa_noche"),
        sa.CheckConstraint(
            "estado_operativo IN ('habilitada', 'mantenimiento', 'fuera_de_servicio')",
            name="ck_habitacion_estado_operativo",
        ),
    )


def downgrade() -> None:
    op.drop_table("habitacion")
