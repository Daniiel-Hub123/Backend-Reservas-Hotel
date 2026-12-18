from sqlalchemy.orm import Session

from app.clientes.model import Cliente
from app.configuracion.service import Conflicto, RecursoInexistente
from app.habitaciones.repository import buscar_habitacion
from app.huespedes.model import HuespedReserva
from app.huespedes.repository import HuespedRepository
from app.huespedes.schema import HuespedCreate
from app.reservas.model import ESTADOS_VIGENTES
from app.reservas.repository import bloquear_reserva, buscar_reserva


class HuespedService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = HuespedRepository(db)

    def registrar(self, payload: HuespedCreate) -> HuespedReserva:
        reserva = bloquear_reserva(self.db, payload.reserva_id)
        if reserva is None:
            raise RecursoInexistente("La reserva indicada no existe.")
        if reserva.estado not in ESTADOS_VIGENTES:
            raise Conflicto("Solo se agregan huéspedes a reservas confirmadas o en curso.")

        habitacion = buscar_habitacion(self.db, reserva.habitacion_id)
        if self.repo.contar_por_reserva(reserva.id) >= habitacion.capacidad_maxima:
            raise Conflicto("Se excede la capacidad máxima de la habitación para esta reserva.")

        cliente_id = payload.cliente_id
        if payload.es_titular:
            if cliente_id is not None and cliente_id != reserva.cliente_titular_id:
                raise Conflicto("El huésped marcado como titular debe corresponder al titular de la reserva.")
            cliente_id = reserva.cliente_titular_id
        if cliente_id is not None and self.db.get(Cliente, cliente_id) is None:
            raise RecursoInexistente("El cliente indicado no existe.")

        huesped = HuespedReserva(
            reserva_id=reserva.id,
            cliente_id=cliente_id,
            nombre_completo=payload.nombre_completo,
            documento=payload.documento,
            nacionalidad=payload.nacionalidad,
            es_titular=payload.es_titular,
        )
        return self.repo.create(huesped)

    def listar_por_reserva(self, reserva_id: int) -> list[HuespedReserva]:
        if buscar_reserva(self.db, reserva_id) is None:
            raise RecursoInexistente("La reserva indicada no existe.")
        return self.repo.list_by_reserva(reserva_id)
