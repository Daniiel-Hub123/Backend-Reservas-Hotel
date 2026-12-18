from sqlalchemy import select
from sqlalchemy.orm import Session

from app.clientes.model import Cliente
from app.reservas.model import Reserva


class ClienteRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_by_id(self, cliente_id: int, *, bloquear: bool = False) -> Cliente | None:
        return self.db.get(Cliente, cliente_id, populate_existing=bloquear, with_for_update=bloquear)

    def get_by_documento(self, tipo_documento: str, numero_documento: str) -> Cliente | None:
        consulta = select(Cliente).where(
            Cliente.tipo_documento == tipo_documento,
            Cliente.numero_documento == numero_documento,
        )
        return self.db.scalar(consulta)

    def list_all(self, documento: str | None, nombre: str | None) -> list[Cliente]:
        consulta = select(Cliente)
        if documento:
            consulta = consulta.where(Cliente.numero_documento == documento.strip())
        if nombre:
            consulta = consulta.where(Cliente.nombre_completo.icontains(nombre.strip(), autoescape=True))
        return list(self.db.scalars(consulta.order_by(Cliente.id)))

    def tiene_reservas(self, cliente_id: int) -> bool:
        consulta = select(Reserva.id).where(Reserva.cliente_titular_id == cliente_id).limit(1)
        return self.db.scalar(consulta) is not None

    def guardar(self, cliente: Cliente) -> Cliente:
        self.db.add(cliente)
        self.db.commit()
        self.db.refresh(cliente)
        return cliente
