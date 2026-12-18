from typing import Optional
from sqlalchemy.orm import Session
from app.clientes.model import Cliente


class ClienteRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, cliente_id: int) -> Optional[Cliente]:
        return self.db.query(Cliente).filter(Cliente.id == cliente_id).first()

    def get_by_documento(self, tipo_documento: str, numero_documento: str) -> Optional[Cliente]:
        return (
            self.db.query(Cliente)
            .filter(
                Cliente.tipo_documento == tipo_documento,
                Cliente.numero_documento == numero_documento,
            )
            .first()
        )

    def list_all(self) -> list[Cliente]:
        return self.db.query(Cliente).order_by(Cliente.id).all()

    def create(self, cliente: Cliente) -> Cliente:
        self.db.add(cliente)
        self.db.commit()
        self.db.refresh(cliente)
        return cliente

    def update(self, cliente: Cliente) -> Cliente:
        self.db.commit()
        self.db.refresh(cliente)
        return cliente