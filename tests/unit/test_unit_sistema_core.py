"""Pruebas unitarias del núcleo de la aplicación (sistema, database y main).

Alineadas con RNF-03 (mensajes claros en español) y SDD § 4.2 (arquitectura en capas).
"""
from __future__ import annotations

import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.configuracion.service import AccesoNoAutorizado, Conflicto, RecursoInexistente
from app.database import create_database_engine, get_database_url, get_session
from app.habitaciones.service import DatosInvalidos
from app.main import create_app, mensaje_validacion
from app.sistema.repository import DatabaseRepository
from app.sistema.service import HealthService


class SistemaCoreUnitTest(unittest.TestCase):
    """Pruebas aisladas para app.sistema, app.database y app.main."""

    def test_health_service_devuelve_disponible_cuando_repositorio_responde(self) -> None:
        repo = MagicMock(spec=DatabaseRepository)
        repo.is_available.return_value = True
        resultado = HealthService(repo).database_status()
        self.assertEqual(resultado.estado, "disponible")
        repo.is_available.assert_called_once()

    def test_health_service_devuelve_no_disponible_cuando_repositorio_falla(self) -> None:
        repo = MagicMock(spec=DatabaseRepository)
        repo.is_available.return_value = False
        resultado = HealthService(repo).database_status()
        self.assertEqual(resultado.estado, "no_disponible")

    def test_database_repository_is_available_con_engine_nulo_y_con_conexion_valida(self) -> None:
        self.assertFalse(DatabaseRepository(None).is_available())

        engine = MagicMock()
        conexion = MagicMock()
        conexion.execute.return_value.scalar_one.return_value = 1
        engine.connect.return_value.__enter__.return_value = conexion
        self.assertTrue(DatabaseRepository(engine).is_available())
        conexion.execute.assert_called_once()

        # Falla de conexión DBAPIError -> False
        engine.connect.side_effect = OperationalError("SELECT 1", {}, Exception("sin conexion"))
        self.assertFalse(DatabaseRepository(engine).is_available())

    def test_get_database_url_y_create_database_engine(self) -> None:
        with patch.dict(os.environ, {"DATABASE_URL": "postgresql+psycopg://u:p@localhost/db"}, clear=False):
            self.assertEqual(get_database_url(), "postgresql+psycopg://u:p@localhost/db")
        with patch.dict(os.environ, {"DATABASE_URL": ""}, clear=False):
            self.assertIsNone(get_database_url())

        with patch("app.database.create_engine", return_value="engine-mock") as crear:
            motor = create_database_engine("postgresql+psycopg://u:p@localhost/db")
            self.assertEqual(motor, "engine-mock")
            crear.assert_called_once()

    def test_get_session_retorna_503_sin_fabrica_y_entrega_sesion_cuando_existe(self) -> None:
        req_sin_fabrica = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(session_factory=None)))
        gen = get_session(req_sin_fabrica)
        with self.assertRaises(HTTPException) as ctx:
            next(gen)
        self.assertEqual(ctx.exception.status_code, 503)

        sesion_mock = MagicMock()
        fabrica = MagicMock()
        fabrica.return_value.__enter__.return_value = sesion_mock
        req_con_fabrica = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(session_factory=fabrica)))
        sesiones = list(get_session(req_con_fabrica))
        self.assertEqual(sesiones, [sesion_mock])

    def test_mensaje_validacion_traduce_todos_los_errores_al_espanol(self) -> None:
        casos = [
            (("missing", "motivo", {}, "/api/v1/reservas/1/cancelar"), "Indica el motivo de la cancelación."),
            (("missing", "motivo", {}, "/api/v1/facturas/1/anular"), "Indica un motivo."),
            (("missing", "nombre", {}, ""), "Completa este campo."),
            (("string_too_short", "nombre", {"min_length": 3}, ""), "Escribe al menos 3 caracteres."),
            (("too_long", "contrasena", {"max_length": 128}, ""), "Escribe como máximo 128 caracteres."),
            (("string_pattern_mismatch", "hora_entrada", {}, ""), "Usa el formato HH:MM de 24 horas, por ejemplo 14:00."),
            (("decimal_max_digits", "impuesto", {}, ""), "Escribe un porcentaje entre 0 y 100 con hasta dos decimales."),
            (("literal_error", "clasificacion", {}, ""), "Elige activo, pasivo, patrimonio, ingreso o gasto."),
            (("literal_error", "forma_pago", {}, ""), "Elige efectivo, tarjeta o transferencia."),
            (("literal_error", "estado_operativo", {}, ""), "Elige habilitada, mantenimiento o fuera_de_servicio."),
            (("literal_error", "estado", {}, ""), "Elige confirmada, en_curso, finalizada o cancelada."),
            (("greater_than", "capacidad_maxima", {}, ""), "Escribe un número entero mayor que 0."),
            (("date_from_datetime_parsing", "fecha_entrada", {}, ""), "Usa una fecha válida en formato AAAA-MM-DD."),
            (("decimal_parsing", "importe", {}, ""), "Escribe un importe mayor que 0.00 con hasta dos decimales."),
            (("greater_than_equal", "precio_unitario", {}, ""), "Escribe un precio mayor o igual a 0.00 con hasta dos decimales."),
            (("literal_error", "tipo", {}, ""), "Elige ingreso, gasto o reverso."),
            (("literal_error", "detalle", {}, ""), "Elige diario o tipo."),
            (("greater_than", "cuenta_id", {}, ""), "Escribe un número entero mayor que 0."),
            (("greater_than", "tarifa_noche", {}, ""), "Escribe una tarifa mayor que 0.00 con hasta dos decimales."),
            (("zona_horaria_invalida", "zona_horaria", {}, ""), "Usa una zona horaria como America/Guayaquil."),
            (("texto_con_nulo", "nombre", {}, ""), "Quita los caracteres nulos del texto."),
            (("otro_error_desconocido", "campo", {}, ""), "Revisa el valor de este campo."),
        ]
        for args, esperado in casos:
            with self.subTest(args=args):
                self.assertEqual(mensaje_validacion(*args), esperado)

    def test_manejadores_de_excepciones_http_en_create_app(self) -> None:
        api = create_app(database_url=None)

        @api.get("/_test/401")
        def _r401() -> None:
            raise AccesoNoAutorizado()

        @api.get("/_test/404")
        def _r404() -> None:
            raise RecursoInexistente("No encontrado.")

        @api.get("/_test/409")
        def _r409() -> None:
            raise Conflicto("Conflicto de negocio.")

        @api.get("/_test/422-negocio")
        def _r422() -> None:
            raise DatosInvalidos("Dato fuera de rango.")

        @api.get("/_test/503")
        def _r503() -> None:
            raise OperationalError("SELECT 1", {}, Exception("conexion perdida"))

        with TestClient(api) as client:
            r401 = client.get("/_test/401")
            self.assertEqual(r401.status_code, 401)
            self.assertEqual(r401.headers.get("www-authenticate"), "Bearer")

            r404 = client.get("/_test/404")
            self.assertEqual(r404.status_code, 404)
            self.assertEqual(r404.json()["detail"], "No encontrado.")

            r409 = client.get("/_test/409")
            self.assertEqual(r409.status_code, 409)
            self.assertEqual(r409.json()["detail"], "Conflicto de negocio.")

            r422 = client.get("/_test/422-negocio")
            self.assertEqual(r422.status_code, 422)
            self.assertEqual(r422.json()["detail"], "Dato fuera de rango.")

            r503 = client.get("/_test/503")
            self.assertEqual(r503.status_code, 503)
            self.assertEqual(r503.json()["detail"], "PostgreSQL no está disponible.")

            # Error de validación Pydantic sobre login (omite valor original por seguridad RNF-01)
            api.dependency_overrides[get_session] = lambda: MagicMock()
            r_val = client.post("/api/v1/auth/login", json={"nombre_usuario": "", "contrasena": ""})
            self.assertEqual(r_val.status_code, 422)
            self.assertTrue(all("input" not in err for err in r_val.json()["detail"]))


if __name__ == "__main__":
    unittest.main()
