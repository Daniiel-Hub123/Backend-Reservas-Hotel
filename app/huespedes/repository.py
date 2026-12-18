from sqlalchemy.orm import Session
from app.huespedes.model import HuespedReserva


class HuespedRepository:
    def __init__(self, db: Session):
        self.db = db

    def list_by_reserva(self, reserva_id: int) -> list[HuespedReserva]:
        return self.db.query(HuespedReserva).filter(HuespedReserva.reserva_id == reserva_id).all()

    def create(self, huesped: HuespedReserva) -> HuespedReserva:
        self.db.add(huesped)
        self.db.commit()
        self.db.refresh(huesped)
        return huesped