"""Conectar el titular con la reserva y completar los datos de contacto y huésped."""

from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005_clientes_huespedes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("clientes", sa.Column("direccion", sa.String(200)))
    op.add_column("huespedes_reserva", sa.Column("nacionalidad", sa.String(80)))
    op.create_index("ix_clientes_numero_documento", "clientes", ["numero_documento"])
    op.create_index("ix_huespedes_reserva_reserva_id", "huespedes_reserva", ["reserva_id"])
    # Conserva las reservas de prueba de BE-04 y exige un titular registrado en las nuevas.
    op.create_foreign_key(
        "fk_reserva_cliente_titular", "reserva", "clientes",
        ["cliente_titular_id"], ["id"], postgresql_not_valid=True,
    )


def downgrade() -> None:
    op.drop_constraint("fk_reserva_cliente_titular", "reserva", type_="foreignkey")
    op.drop_index("ix_huespedes_reserva_reserva_id", table_name="huespedes_reserva")
    op.drop_index("ix_clientes_numero_documento", table_name="clientes")
    op.drop_column("huespedes_reserva", "nacionalidad")
    op.drop_column("clientes", "direccion")
