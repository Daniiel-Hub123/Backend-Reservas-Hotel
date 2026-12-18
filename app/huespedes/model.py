from sqlalchemy import Boolean, Column, ForeignKey, Integer, String, false
from app.database import Base


class HuespedReserva(Base):
    __tablename__ = "huespedes_reserva"

    id = Column(Integer, primary_key=True)
    reserva_id = Column(Integer, ForeignKey("reserva.id", ondelete="CASCADE"), nullable=False, index=True)
    cliente_id = Column(Integer, ForeignKey("clientes.id"), nullable=True)
    nombre_completo = Column(String(150), nullable=False)
    documento = Column(String(30), nullable=False)
    nacionalidad = Column(String(80), nullable=True)
    es_titular = Column(Boolean, server_default=false(), nullable=False)
