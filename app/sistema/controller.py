from fastapi import APIRouter, Response, status

from app.sistema.model import HealthStatus
from app.sistema.service import HealthService


def create_system_router(service: HealthService) -> APIRouter:
    router = APIRouter(prefix="/salud", tags=["Sistema"])

    @router.get("", summary="Consultar si la API está activa")
    def api_status() -> HealthStatus:
        return HealthStatus(estado="disponible")

    @router.get(
        "/base-de-datos",
        summary="Comprobar la conexión con PostgreSQL",
        responses={
            status.HTTP_503_SERVICE_UNAVAILABLE: {
                "model": HealthStatus,
                "description": "Base de datos sin configurar o inaccesible.",
            }
        },
    )
    def database_status(response: Response) -> HealthStatus:
        health = service.database_status()
        if health.estado == "no_disponible":
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return health

    return router
