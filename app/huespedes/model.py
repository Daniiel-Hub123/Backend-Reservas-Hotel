from sqlalchemy import Boolean, Column, ForeignKey, Integer, String
from app.database import Base


class HuespedReserva(Base):
    __tablename__ = "huespedes_reserva"

    id = Column(Integer, primary_key=True, index=True)
    reserva_id = Column(Integer, ForeignKey("reservas.id", ondelete="CASCADE"), nullable=False, index=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    nombre_completo = Column(String(150), nullable=False)
    documento = Column(String(30), nullable=False)
    es_titular = Column(Boolean, default=False, nullable=False)