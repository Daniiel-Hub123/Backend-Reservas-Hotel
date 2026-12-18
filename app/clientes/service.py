from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from app.clientes.model import Cliente
from app.clientes.repository import ClienteRepository
from app.clientes.schema import ClienteCreate, ClienteUpdate


class ClienteService:
    def __init__(self, db: Session):
        self.repo = ClienteRepository(db)

    def crear(self, payload: ClienteCreate) -> Cliente:
        tipo = payload.tipo_documento.strip().upper()
        numero = payload.numero_documento.strip()
        if self.repo.get_by_documento(tipo, numero):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ya existe un cliente con ese tipo y número de documento.",
            )
        cliente = Cliente(
            tipo_documento=tipo,
            numero_documento=numero,
            nombre_completo=payload.nombre_completo.strip(),
            correo=payload.correo,
            telefono=payload.telefono,
        )
        return self.repo.create(cliente)

    def listar(self) -> list[Cliente]:
        return self.repo.list_all()

    def obtener(self, cliente_id: int) -> Cliente:
        cliente = self.repo.get_by_id(cliente_id)
        if not cliente:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cliente no encontrado.")
        return cliente

    def actualizar(self, cliente_id: int, payload: ClienteUpdate) -> Cliente:
        cliente = self.obtener(cliente_id)
        if payload.nombre_completo is not None:
            cliente.nombre_completo = payload.nombre_completo.strip()
        if payload.correo is not None:
            cliente.correo = payload.correo
        if payload.telefono is not None:
            cliente.telefono = payload.telefono
        return self.repo.update(cliente)