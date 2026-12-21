"""Movimientos económicos (ingresos, gastos y reversos).

Reemplaza la tabla provisional ``movimiento_pago`` de 0007 y conserva sus datos.

Revision ID: 0008
Revises: 0007
"""
from alembic import op
import sqlalchemy as sa

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None

ZONA_HOTEL = "COALESCE((SELECT zona_horaria FROM parametros_hotel WHERE id = 1), 'UTC')"


def upgrade() -> None:
    op.create_table(
        "movimiento",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tipo", sa.String(10), nullable=False),
        sa.Column("fecha", sa.Date(), nullable=False),
        sa.Column("concepto", sa.String(250), nullable=False),
        sa.Column("referencia", sa.String(100), nullable=False),
        sa.Column("importe", sa.Numeric(12, 2), nullable=False),
        sa.Column("cuenta_id", sa.Integer(), sa.ForeignKey("cuenta_contable.id"), nullable=False),
        sa.Column("pago_id", sa.Integer(), sa.ForeignKey("pago.id")),
        sa.Column("factura_id", sa.Integer(), sa.ForeignKey("factura.id")),
        sa.Column("reserva_id", sa.Integer(), sa.ForeignKey("reserva.id")),
        sa.Column("proveedor", sa.String(120)),
        sa.Column("comprobante", sa.String(50)),
        sa.Column("movimiento_original_id", sa.Integer(), sa.ForeignKey("movimiento.id")),
        sa.Column("motivo", sa.String(250)),
        sa.Column("usuario_id", sa.Integer(), sa.ForeignKey("usuario.id"), nullable=False),
        sa.Column("registrado_en", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("tipo IN ('ingreso', 'gasto', 'reverso')", name="ck_movimiento_tipo"),
        sa.CheckConstraint(
            "(tipo = 'reverso' AND importe < 0) OR (tipo <> 'reverso' AND importe > 0)",
            name="ck_movimiento_importe_signo",
        ),
        sa.CheckConstraint(
            "(tipo = 'reverso') = (movimiento_original_id IS NOT NULL)", name="ck_movimiento_reverso_original"
        ),
        sa.CheckConstraint("tipo <> 'reverso' OR motivo IS NOT NULL", name="ck_movimiento_reverso_motivo"),
        sa.CheckConstraint(
            "tipo <> 'gasto' OR (proveedor IS NOT NULL AND comprobante IS NOT NULL)",
            name="ck_movimiento_gasto_comprobante",
        ),
        sa.CheckConstraint("tipo <> 'ingreso' OR pago_id IS NOT NULL", name="ck_movimiento_ingreso_pago"),
        sa.UniqueConstraint("movimiento_original_id", name="uq_movimiento_original"),
        sa.UniqueConstraint("proveedor", "comprobante", name="uq_movimiento_proveedor_comprobante"),
    )
    op.create_index("ix_movimiento_cuenta_id", "movimiento", ["cuenta_id"])
    op.create_index("ix_movimiento_pago_id", "movimiento", ["pago_id"])
    op.create_index(
        "uq_movimiento_ingreso_pago", "movimiento", ["pago_id"], unique=True,
        postgresql_where=sa.text("tipo = 'ingreso'"),
    )
    op.create_index("ix_movimiento_fecha_id", "movimiento", ["fecha", "id"])

    # Conserva los ingresos y reversos que Pagos registró en la tabla provisional.
    op.execute(f"""
        INSERT INTO movimiento (tipo, fecha, concepto, referencia, importe, cuenta_id, pago_id,
                                factura_id, reserva_id, usuario_id, registrado_en)
        SELECT 'ingreso', (mp.fecha AT TIME ZONE {ZONA_HOTEL})::date,
               'Cobro factura N.º ' || f.numero || ' – reserva ' || r.codigo_reserva,
               COALESCE(p.referencia, 'PAGO-' || p.id), mp.importe, mp.cuenta_id, p.id, f.id, r.id,
               p.usuario_registro_id, mp.fecha
        FROM movimiento_pago mp
        JOIN pago p ON p.id = mp.pago_id
        JOIN factura f ON f.id = p.factura_id
        JOIN reserva r ON r.id = f.reserva_id
        WHERE mp.tipo = 'ingreso'
        ORDER BY mp.id
    """)
    op.execute(f"""
        INSERT INTO movimiento (tipo, fecha, concepto, referencia, importe, cuenta_id, pago_id,
                                factura_id, reserva_id, movimiento_original_id, motivo, usuario_id, registrado_en)
        SELECT 'reverso', (mp.fecha AT TIME ZONE {ZONA_HOTEL})::date,
               LEFT('Reverso: ' || ing.concepto, 250), ing.referencia, -mp.importe, mp.cuenta_id,
               p.id, f.id, f.reserva_id, ing.id, COALESCE(p.motivo_anulacion, 'Anulación del pago'),
               COALESCE(p.usuario_anulacion_id, p.usuario_registro_id), mp.fecha
        FROM movimiento_pago mp
        JOIN movimiento ing ON ing.pago_id = mp.pago_id AND ing.tipo = 'ingreso'
        JOIN pago p ON p.id = mp.pago_id
        JOIN factura f ON f.id = p.factura_id
        WHERE mp.tipo = 'reverso'
        ORDER BY mp.id
    """)

    op.drop_index("ix_movimiento_pago_pago_id", table_name="movimiento_pago")
    op.drop_table("movimiento_pago")


def downgrade() -> None:
    """Restaura la tabla provisional. Los gastos no tienen equivalente y se descartan."""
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
    op.execute("""
        INSERT INTO movimiento_pago (pago_id, cuenta_id, tipo, importe, fecha)
        SELECT pago_id, cuenta_id, tipo, ABS(importe), registrado_en
        FROM movimiento
        WHERE pago_id IS NOT NULL AND tipo IN ('ingreso', 'reverso')
        ORDER BY id
    """)
    op.drop_index("ix_movimiento_fecha_id", table_name="movimiento")
    op.drop_index("uq_movimiento_ingreso_pago", table_name="movimiento")
    op.drop_index("ix_movimiento_pago_id", table_name="movimiento")
    op.drop_index("ix_movimiento_cuenta_id", table_name="movimiento")
    op.drop_table("movimiento")
