from alembic import op
import sqlalchemy as sa

revision = "0005_clientes_huespedes"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "clientes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo_documento", sa.String(20), nullable=False),
        sa.Column("numero_documento", sa.String(30), nullable=False),
        sa.Column("nombre_completo", sa.String(150), nullable=False),
        sa.Column("correo", sa.String(120), nullable=True),
        sa.Column("telefono", sa.String(30), nullable=True),
        sa.Column("creado_en", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("tipo_documento", "numero_documento", name="uq_cliente_doc"),
    )
    op.create_table(
        "huespedes_reserva",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reserva_id", sa.Integer(), sa.ForeignKey("reserva.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cliente_id", sa.Integer(), sa.ForeignKey("clientes.id"), nullable=True),
        sa.Column("nombre_completo", sa.String(150), nullable=False),
        sa.Column("documento", sa.String(30), nullable=False),
        sa.Column("es_titular", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_table("huespedes_reserva")
    op.drop_table("clientes")