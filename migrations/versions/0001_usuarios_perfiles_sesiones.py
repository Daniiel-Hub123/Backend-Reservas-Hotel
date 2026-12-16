"""Crear las tablas de usuarios, perfiles y sesiones."""

from alembic import op
import sqlalchemy as sa

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    perfil = op.create_table(
        "perfil",
        sa.Column("codigo", sa.String(25), primary_key=True),
        sa.Column("nombre", sa.String(70), nullable=False),
    )
    op.bulk_insert(perfil, [
        {"codigo": "administrador", "nombre": "Administrador"},
        {"codigo": "recepcionista", "nombre": "Recepcionista"},
        {"codigo": "contabilidad", "nombre": "Responsable contable"},
    ])
    op.create_table(
        "usuario",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre_completo", sa.String(120), nullable=False),
        sa.Column("nombre_usuario", sa.String(40), nullable=False),
        sa.Column("clave_hash", sa.String(255), nullable=False),
        sa.Column("perfil_codigo", sa.String(25), sa.ForeignKey("perfil.codigo"), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.UniqueConstraint("nombre_usuario", name="uq_usuario_nombre_usuario"),
    )
    op.create_table(
        "sesion",
        sa.Column("token_hash", sa.String(64), primary_key=True),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("ultima_actividad", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_sesion_usuario_id", "sesion", ["usuario_id"])


def downgrade() -> None:
    op.drop_table("sesion")
    op.drop_table("usuario")
    op.drop_table("perfil")
