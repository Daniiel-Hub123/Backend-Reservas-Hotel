"""Crear el plan de cuentas y la configuración del hotel."""

from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cuenta_contable",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("codigo", sa.String(25), nullable=False),
        sa.Column("nombre", sa.String(120), nullable=False),
        sa.Column("clasificacion", sa.String(12), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.Column("tiene_movimientos", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("codigo", name="uq_cuenta_contable_codigo"),
        sa.CheckConstraint(
            "clasificacion IN ('activo', 'pasivo', 'patrimonio', 'ingreso', 'gasto')",
            name="ck_cuenta_contable_clasificacion",
        ),
    )
    moneda = op.create_table(
        "moneda",
        sa.Column("codigo", sa.String(3), primary_key=True),
        sa.Column("nombre", sa.String(70), nullable=False),
    )
    op.bulk_insert(moneda, [
        {"codigo": "USD", "nombre": "Dólar estadounidense"},
        {"codigo": "EUR", "nombre": "Euro"},
    ])
    parametros = op.create_table(
        "parametros_hotel",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nombre_comercial", sa.String(120)),
        sa.Column("direccion", sa.String(200)),
        sa.Column("telefono", sa.String(35)),
        sa.Column("moneda", sa.String(3), sa.ForeignKey("moneda.codigo")),
        sa.Column("zona_horaria", sa.String(80)),
        sa.Column("hora_entrada", sa.String(5)),
        sa.Column("hora_salida", sa.String(5)),
        sa.Column("impuesto", sa.Numeric(5, 2)),
        sa.Column("cuenta_hospedaje_id", sa.Integer(), sa.ForeignKey("cuenta_contable.id")),
        sa.Column("tiene_operaciones_monetarias", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint("id = 1", name="ck_parametros_hotel_unico"),
        sa.CheckConstraint("impuesto BETWEEN 0 AND 100", name="ck_parametros_hotel_impuesto"),
    )
    op.bulk_insert(parametros, [{"id": 1}])


def downgrade() -> None:
    op.drop_table("parametros_hotel")
    op.drop_table("moneda")
    op.drop_table("cuenta_contable")
