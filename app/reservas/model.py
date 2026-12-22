from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

CONFIRMADA = "confirmada"
EN_CURSO = "en_curso"
FINALIZADA = "finalizada"
CANCELADA = "cancelada"
ESTADOS_RESERVA = (CONFIRMADA, EN_CURSO, FINALIZADA, CANCELADA)
ESTADOS_VIGENTES = (CONFIRMADA, EN_CURSO)


class Reserva(Base):
    __tablename__ = "reserva"
    __table_args__ = (
        UniqueConstraint("codigo_reserva", name="uq_reserva_codigo_reserva"),
        CheckConstraint("cliente_titular_id > 0", name="ck_reserva_cliente_titular_id"),
        CheckConstraint("fecha_salida > fecha_entrada", name="ck_reserva_fechas"),
        CheckConstraint("noches > 0", name="ck_reserva_noches"),
        CheckConstraint("tarifa_aplicada > 0", name="ck_reserva_tarifa_aplicada"),
        CheckConstraint("total_estimado > 0", name="ck_reserva_total_estimado"),
        CheckConstraint(
            "estado IN ('confirmada', 'en_curso', 'finalizada', 'cancelada')",
            name="ck_reserva_estado",
        ),
        Index(
            "ix_reserva_habitacion_estado_fechas",
            "habitacion_id",
            "estado",
            "fecha_entrada",
            "fecha_salida",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo_reserva: Mapped[str] = mapped_column(String(20))
    cliente_titular_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id", name="fk_reserva_cliente_titular", postgresql_not_valid=True),
        index=True,
    )
    habitacion_id: Mapped[int] = mapped_column(ForeignKey("habitacion.id"), index=True)
    fecha_entrada: Mapped[date] = mapped_column(Date)
    fecha_salida: Mapped[date] = mapped_column(Date)
    noches: Mapped[int]
    tarifa_aplicada: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    total_estimado: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    estado: Mapped[str] = mapped_column(String(20), index=True)
    usuario_registro_id: Mapped[int] = mapped_column(ForeignKey("usuario.id"))
    fecha_registro: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    fecha_check_in: Mapped[date | None] = mapped_column(Date)
    fecha_check_out: Mapped[date | None] = mapped_column(Date)
    motivo_cancelacion: Mapped[str | None] = mapped_column(String(250))
    usuario_cancelacion_id: Mapped[int | None] = mapped_column(ForeignKey("usuario.id"))
    fecha_cancelacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    def se_solapa_con(self, fecha_entrada: date, fecha_salida: date) -> bool:
        return self.fecha_entrada < fecha_salida and self.fecha_salida > fecha_entrada
