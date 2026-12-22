from datetime import date
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, ForeignKey, Numeric, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base

HABILITADA = "habilitada"
MANTENIMIENTO = "mantenimiento"
FUERA_DE_SERVICIO = "fuera_de_servicio"
ESTADOS_HABITACION = (HABILITADA, MANTENIMIENTO, FUERA_DE_SERVICIO)


class Habitacion(Base):
    __tablename__ = "habitacion"
    __table_args__ = (
        UniqueConstraint("numero", name="uq_habitacion_numero"),
        CheckConstraint("capacidad_maxima > 0", name="ck_habitacion_capacidad_maxima"),
        CheckConstraint("tarifa_noche > 0", name="ck_habitacion_tarifa_noche"),
        CheckConstraint(
            "estado_operativo IN ('habilitada', 'mantenimiento', 'fuera_de_servicio')",
            name="ck_habitacion_estado_operativo",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String(20))
    tipo: Mapped[str] = mapped_column(String(50))
    capacidad_maxima: Mapped[int]
    tarifa_noche: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    estado_operativo: Mapped[str] = mapped_column(String(20))

    def es_reservable(self) -> bool:
        return self.estado_operativo == HABILITADA


class EstadoHabitacionHistorico(Base):
    __tablename__ = "estado_habitacion_historial"

    id: Mapped[int] = mapped_column(primary_key=True)
    habitacion_id: Mapped[int] = mapped_column(ForeignKey("habitacion.id"), index=True)
    desde: Mapped[date | None] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(20))
