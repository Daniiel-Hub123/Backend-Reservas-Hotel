from datetime import date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.clientes.model import Cliente
from app.clientes.repository import ClienteRepository
from app.clientes.schema import ClienteCreate, ClienteUpdate, HistorialCliente, ReservaEnHistorial
from app.configuracion.service import Conflicto, RecursoInexistente
from app.facturacion.repository import estados_por_reserva
from app.habitaciones.repository import numeros_por_habitacion
from app.habitaciones.service import DatosInvalidos
from app.reservas.schema import ReservaPublica
from app.reservas.service import listar_reservas


class ClienteService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = ClienteRepository(db)

    def crear(self, payload: ClienteCreate) -> Cliente:
        tipo = payload.tipo_documento.upper().replace("É", "E")
        if tipo not in ("CEDULA", "RUC", "PASAPORTE"):
            raise DatosInvalidos("Elige cédula, RUC o pasaporte como tipo de documento.")
        if self.repo.get_by_documento(tipo, payload.numero_documento) is not None:
            raise Conflicto("Ya existe un cliente con ese tipo y número de documento.")
        cliente = Cliente(**payload.model_dump(exclude={"tipo_documento"}), tipo_documento=tipo)
        return self.guardar(cliente)

    def listar(self, documento: str | None, nombre: str | None) -> list[Cliente]:
        return self.repo.list_all(documento, nombre)

    def obtener(self, cliente_id: int, *, bloquear: bool = False) -> Cliente:
        cliente = self.repo.get_by_id(cliente_id, bloquear=bloquear)
        if cliente is None:
            raise RecursoInexistente("El cliente indicado no existe.")
        return cliente

    def actualizar(self, cliente_id: int, payload: ClienteUpdate) -> Cliente:
        cliente = self.obtener(cliente_id, bloquear=True)
        cambios = payload.model_dump(exclude_unset=True)
        for obligatorio in ("nombre_completo", "numero_documento", "telefono"):
            if obligatorio in cambios and cambios[obligatorio] is None:
                raise DatosInvalidos(f"Completa el campo {obligatorio}.")
        if (
            "numero_documento" in cambios
            and cambios["numero_documento"] != cliente.numero_documento
            and self.repo.tiene_reservas(cliente_id)
        ):
            raise Conflicto("El documento se conserva cuando el cliente tiene reservas asociadas.")
        for campo, valor in cambios.items():
            setattr(cliente, campo, valor)
        return self.guardar(cliente)

    def guardar(self, cliente: Cliente) -> Cliente:
        try:
            return self.repo.guardar(cliente)
        except IntegrityError as error:
            self.db.rollback()
            if error.orig.diag.constraint_name == "uq_cliente_doc":
                raise Conflicto("Ya existe un cliente con ese tipo y número de documento.") from error
            raise

    def historial(
        self, cliente_id: int, estado: str | None, fecha_desde: date | None, fecha_hasta: date | None
    ) -> HistorialCliente:
        self.obtener(cliente_id)
        reservas = listar_reservas(
            self.db, cliente_titular_id=cliente_id, estado=estado,
            fecha_desde=fecha_desde, fecha_hasta=fecha_hasta,
        )
        estados = estados_por_reserva(self.db, [reserva.id for reserva in reservas])
        habitaciones = numeros_por_habitacion(self.db, {reserva.habitacion_id for reserva in reservas})
        return HistorialCliente(
            reservas=[
                ReservaEnHistorial(
                    **ReservaPublica.model_validate(reserva).model_dump(),
                    habitacion=habitaciones[reserva.habitacion_id],
                    estado_facturacion=estados.get(reserva.id, "sin_facturar"),
                )
                for reserva in reservas
            ],
            mensaje=None if reservas else "El cliente no registra historial de reservas para esta consulta.",
        )
