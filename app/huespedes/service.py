from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.huespedes.model import HuespedReserva
from app.huespedes.repository import HuespedRepository
from app.huespedes.schema import HuespedCreate


class HuespedService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = HuespedRepository(db)

    def registrar(self, payload: HuespedCreate) -> HuespedReserva:
        # Ajusta nombres de columnas si reservas/habitaciones usan otro esquema en tu repo
        fila = self.db.execute(
            text(
                """
                SELECT r.id, h.capacidad
                FROM reservas r
                JOIN habitaciones h ON h.id = r.habitacion_id
                WHERE r.id = :reserva_id
                """
            ),
            {"reserva_id": payload.reserva_id},
        ).first()
        if not fila:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserva no encontrada.")

        capacidad = fila.capacidad
        actuales = len(self.repo.list_by_reserva(payload.reserva_id))
        if actuales + 1 > capacidad:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Se excede la capacidad máxima de la habitación para esta reserva.",
            )

        huesped = HuespedReserva(
            reserva_id=payload.reserva_id,
            cliente_id=payload.cliente_id,
            nombre_completo=payload.nombre_completo.strip(),
            documento=payload.documento.strip(),
            es_titular=payload.es_titular,
        )
        return self.repo.create(huesped)

    def listar_por_reserva(self, reserva_id: int) -> list[HuespedReserva]:
        return self.repo.list_by_reserva(reserva_id)