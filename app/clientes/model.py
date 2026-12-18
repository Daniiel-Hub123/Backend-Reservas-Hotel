from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint, func
from app.database import Base


class Cliente(Base):
    __tablename__ = "clientes"
    __table_args__ = (
        UniqueConstraint("tipo_documento", "numero_documento", name="uq_cliente_doc"),
    )

    id = Column(Integer, primary_key=True)
    tipo_documento = Column(String(20), nullable=False)
    numero_documento = Column(String(30), nullable=False, index=True)
    nombre_completo = Column(String(150), nullable=False)
    correo = Column(String(120), nullable=True)
    telefono = Column(String(30), nullable=True)
    direccion = Column(String(200), nullable=True)
    creado_en = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
