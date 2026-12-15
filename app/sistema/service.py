from app.sistema.model import HealthStatus
from app.sistema.repository import DatabaseRepository


class HealthService:
    def __init__(self, repository: DatabaseRepository) -> None:
        self.repository = repository

    def database_status(self) -> HealthStatus:
        status = "disponible" if self.repository.is_available() else "no_disponible"
        return HealthStatus(estado=status)
