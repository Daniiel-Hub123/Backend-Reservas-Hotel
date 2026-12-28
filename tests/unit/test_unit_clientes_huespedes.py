"""Pruebas unitarias aisladas de Clientes y Huéspedes (BE-05 y BE-06).

Requisitos cubiertos: RF-CLI-01 a RF-CLI-04.
Diseño de referencia: SDD Fig. 1 (Clases: Cliente–Reserva–Huésped) y Fig. 2 (Entidad–Relación).
"""
from __future__ import annotations

import unittest
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.clientes.model import Cliente
from app.clientes.schema import ClienteCreate, ClienteUpdate, HistorialCliente
from app.clientes.service import ClienteService
from app.configuracion.controller import usuario_actual
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, Usuario
from app.configuracion.service import Conflicto, RecursoInexistente
from app.database import get_session
from app.habitaciones.model import HABILITADA, Habitacion
from app.habitaciones.service import DatosInvalidos
from app.huespedes.model import HuespedReserva
from app.huespedes.schema import HuespedCreate
from app.huespedes.service import HuespedService
from app.main import create_app
from app.reservas.model import CANCELADA, CONFIRMADA, Reserva


def _cliente_fake(cid: int = 1, numero: str = "0102030405") -> Cliente:
    return Cliente(
        id=cid,
        tipo_documento="CEDULA",
        numero_documento=numero,
        nombre_completo="María Pérez",
        telefono="0999999999",
        correo="maria@hotel.ec",
        direccion="Cuenca",
        creado_en=datetime(2026, 12, 18, 12, 0, tzinfo=UTC),
    )


def _reserva_fake(rid: int = 5, titular_id: int = 1, estado: str = CONFIRMADA) -> Reserva:
    return Reserva(
        id=rid,
        codigo_reserva="RES-00005",
        cliente_titular_id=titular_id,
        habitacion_id=10,
        fecha_entrada=date(2026, 12, 20),
        fecha_salida=date(2026, 12, 22),
        noches=2,
        tarifa_aplicada=Decimal("50.00"),
        total_estimado=Decimal("100.00"),
        estado=estado,
        usuario_registro_id=2,
        fecha_registro=datetime(2026, 12, 19, 10, 0, tzinfo=UTC),
    )


class ClientesServiceUnitTest(unittest.TestCase):
    """Pruebas unitarias de ClienteService (RF-CLI-01, RF-CLI-02, RF-CLI-04)."""

    def test_rf_cli_01_crear_cliente_normaliza_tipo_y_rechaza_duplicados(self) -> None:
        db = MagicMock()
        svc = ClienteService(db)
        svc.repo = MagicMock()
        svc.repo.get_by_documento.return_value = None
        svc.repo.guardar.side_effect = lambda c: c

        payload = ClienteCreate(
            tipo_documento="cédula",
            numero_documento="0102030405",
            nombre_completo="María Pérez",
            telefono="0999999999",
        )
        creado = svc.crear(payload)
        self.assertEqual(creado.tipo_documento, "CEDULA")
        self.assertEqual(creado.numero_documento, "0102030405")

        # Tipo de documento fuera de catálogo -> DatosInvalidos
        with self.assertRaises(DatosInvalidos):
            svc.crear(
                ClienteCreate(
                    tipo_documento="LICENCIA",
                    numero_documento="0102030405",
                    nombre_completo="María Pérez",
                    telefono="0999999999",
                )
            )

        # Documento duplicado -> Conflicto
        svc.repo.get_by_documento.return_value = _cliente_fake()
        with self.assertRaises(Conflicto):
            svc.crear(payload)

        # IntegrityError concurrente uq_cliente_doc -> rollback y Conflicto
        svc.repo.get_by_documento.return_value = None
        orig = SimpleNamespace(diag=SimpleNamespace(constraint_name="uq_cliente_doc"))
        svc.repo.guardar.side_effect = IntegrityError("INSERT", {}, orig)
        with self.assertRaises(Conflicto):
            svc.crear(payload)
        db.rollback.assert_called_once()

    def test_rf_cli_02_listar_obtener_y_actualizar_cliente(self) -> None:
        db = MagicMock()
        svc = ClienteService(db)
        svc.repo = MagicMock()
        cliente = _cliente_fake()

        svc.repo.list_all.return_value = [cliente]
        self.assertEqual(svc.listar("0102", None), [cliente])

        svc.repo.get_by_id.return_value = None
        with self.assertRaises(RecursoInexistente):
            svc.obtener(99)

        # Rechaza asignar None explícito a campo obligatorio
        svc.repo.get_by_id.return_value = cliente
        with self.assertRaises(DatosInvalidos):
            svc.actualizar(1, ClienteUpdate(telefono=None))

        # Impide cambiar numero_documento cuando el cliente tiene reservas asociadas
        svc.repo.tiene_reservas.return_value = True
        with self.assertRaises(Conflicto):
            svc.actualizar(1, ClienteUpdate(numero_documento="9999999999"))

        # Actualización válida de teléfono y correo
        svc.repo.tiene_reservas.return_value = False
        svc.repo.guardar.side_effect = lambda c: c
        actualizado = svc.actualizar(1, ClienteUpdate(telefono="0988888888", correo="nuevo@hotel.ec"))
        self.assertEqual(actualizado.telefono, "0988888888")
        self.assertEqual(actualizado.correo, "nuevo@hotel.ec")

    def test_rf_cli_04_historial_del_titular_con_reservas_y_vacio(self) -> None:
        db = MagicMock()
        svc = ClienteService(db)
        svc.repo = MagicMock()
        svc.repo.get_by_id.return_value = _cliente_fake()
        reserva = _reserva_fake()

        with (
            patch("app.clientes.service.listar_reservas", return_value=[reserva]),
            patch("app.clientes.service.estados_por_reserva", return_value={5: "emitida"}),
            patch("app.clientes.service.numeros_por_habitacion", return_value={10: "202"}),
        ):
            hist = svc.historial(1, None, None, None)
            self.assertIsNone(hist.mensaje)
            self.assertEqual(len(hist.reservas), 1)
            self.assertEqual(hist.reservas[0].habitacion, "202")
            self.assertEqual(hist.reservas[0].estado_facturacion, "emitida")

        with (
            patch("app.clientes.service.listar_reservas", return_value=[]),
            patch("app.clientes.service.estados_por_reserva", return_value={}),
            patch("app.clientes.service.numeros_por_habitacion", return_value={}),
        ):
            vacio = svc.historial(1, None, None, None)
            self.assertEqual(vacio.reservas, [])
            self.assertIn("no registra historial", vacio.mensaje)


class HuespedesServiceUnitTest(unittest.TestCase):
    """Pruebas unitarias de HuespedService (RF-CLI-03)."""

    def test_rf_cli_03_registrar_huesped_capacidad_y_titular(self) -> None:
        db = MagicMock()
        svc = HuespedService(db)
        svc.repo = MagicMock()
        reserva = _reserva_fake(rid=5, titular_id=1, estado=CONFIRMADA)
        hab = Habitacion(id=10, numero="202", tipo="Doble", capacidad_maxima=2, tarifa_noche=Decimal("50.00"), estado_operativo=HABILITADA)
        payload = HuespedCreate(
            reserva_id=5, cliente_id=None, nombre_completo="María Pérez",
            documento="0102030405", nacionalidad="Ecuatoriana", es_titular=True,
        )

        # Reserva inexistente -> 404
        with patch("app.huespedes.service.bloquear_reserva", return_value=None):
            with self.assertRaises(RecursoInexistente):
                svc.registrar(payload)

        # Reserva cancelada -> 409
        with patch("app.huespedes.service.bloquear_reserva", return_value=_reserva_fake(estado=CANCELADA)):
            with self.assertRaises(Conflicto):
                svc.registrar(payload)

        # Exceso de capacidad máxima -> 409
        svc.repo.contar_por_reserva.return_value = 2
        with (
            patch("app.huespedes.service.bloquear_reserva", return_value=reserva),
            patch("app.huespedes.service.buscar_habitacion", return_value=hab),
        ):
            with self.assertRaises(Conflicto):
                svc.registrar(payload)

        # Titular marcado con cliente_id distinto al titular de la reserva -> 409
        svc.repo.contar_por_reserva.return_value = 0
        payload_otro = HuespedCreate(
            reserva_id=5, cliente_id=99, nombre_completo="Otro",
            documento="0909090909", nacionalidad="Ecuatoriana", es_titular=True,
        )
        with (
            patch("app.huespedes.service.bloquear_reserva", return_value=reserva),
            patch("app.huespedes.service.buscar_habitacion", return_value=hab),
        ):
            with self.assertRaises(Conflicto):
                svc.registrar(payload_otro)

        # Cliente vinculado inexistente -> 404
        db.get.return_value = None
        with (
            patch("app.huespedes.service.bloquear_reserva", return_value=reserva),
            patch("app.huespedes.service.buscar_habitacion", return_value=hab),
        ):
            with self.assertRaises(RecursoInexistente):
                svc.registrar(payload)

        # Registro exitoso: es_titular=True toma automáticamente cliente_titular_id de la reserva
        db.get.return_value = _cliente_fake(cid=1)
        svc.repo.create.side_effect = lambda h: h
        with (
            patch("app.huespedes.service.bloquear_reserva", return_value=reserva),
            patch("app.huespedes.service.buscar_habitacion", return_value=hab),
        ):
            huesped = svc.registrar(payload)
            self.assertEqual(huesped.cliente_id, 1)
            self.assertTrue(huesped.es_titular)
            self.assertEqual(huesped.reserva_id, 5)

    def test_listar_huespedes_por_reserva(self) -> None:
        db = MagicMock()
        svc = HuespedService(db)
        svc.repo = MagicMock()
        with patch("app.huespedes.service.buscar_reserva", return_value=None):
            with self.assertRaises(RecursoInexistente):
                svc.listar_por_reserva(55)

        h = HuespedReserva(id=1, reserva_id=5, cliente_id=1, nombre_completo="María", documento="0102030405", nacionalidad="EC", es_titular=True)
        svc.repo.list_by_reserva.return_value = [h]
        with patch("app.huespedes.service.buscar_reserva", return_value=_reserva_fake()):
            self.assertEqual(svc.listar_por_reserva(5), [h])


class ClientesHuespedesControllerUnitTest(unittest.TestCase):
    """Verifica permisos y rutas de clientes y huéspedes."""

    def test_rutas_y_permisos_clientes_y_huespedes(self) -> None:
        api = create_app(database_url=None)
        api.dependency_overrides[get_session] = lambda: MagicMock()
        recep = Usuario(id=2, nombre_completo="Recep", nombre_usuario="recep", clave_hash="h", perfil_codigo=RECEPCIONISTA, activo=True)
        conta = Usuario(id=3, nombre_completo="Conta", nombre_usuario="conta", clave_hash="h", perfil_codigo=CONTABILIDAD, activo=True)
        admin = Usuario(id=1, nombre_completo="Admin", nombre_usuario="admin", clave_hash="h", perfil_codigo=ADMINISTRADOR, activo=True)
        cli = _cliente_fake()
        huesped = HuespedReserva(id=1, reserva_id=5, cliente_id=1, nombre_completo="María", documento="0102030405", nacionalidad="EC", es_titular=True)

        with TestClient(api) as client:
            # Contabilidad puede ver historial, pero no crear clientes ni registrar huéspedes
            api.dependency_overrides[usuario_actual] = lambda: conta
            with patch.object(ClienteService, "historial", return_value=HistorialCliente(reservas=[], mensaje="Sin historial")):
                self.assertEqual(client.get("/api/v1/clientes/1/historial").status_code, 200)
            self.assertEqual(
                client.post(
                    "/api/v1/clientes",
                    json={"tipo_documento": "CEDULA", "numero_documento": "0102030405", "nombre_completo": "María", "telefono": "099"},
                ).status_code,
                403,
            )

            # Recepción ejecuta CRUD de clientes y huéspedes
            api.dependency_overrides[usuario_actual] = lambda: recep
            with patch.object(ClienteService, "crear", return_value=cli):
                self.assertEqual(
                    client.post(
                        "/api/v1/clientes",
                        json={"tipo_documento": "CEDULA", "numero_documento": "0102030405", "nombre_completo": "María", "telefono": "099"},
                    ).status_code,
                    201,
                )
            with patch.object(ClienteService, "listar", return_value=[cli]):
                self.assertEqual(client.get("/api/v1/clientes").status_code, 200)
            with patch.object(ClienteService, "obtener", return_value=cli):
                self.assertEqual(client.get("/api/v1/clientes/1").status_code, 200)
            with patch.object(ClienteService, "actualizar", return_value=cli):
                self.assertEqual(client.put("/api/v1/clientes/1", json={"telefono": "0988"}).status_code, 200)
            with patch.object(HuespedService, "registrar", return_value=huesped):
                self.assertEqual(
                    client.post(
                        "/api/v1/huespedes",
                        json={"reserva_id": 5, "nombre_completo": "María", "documento": "0102030405", "nacionalidad": "EC", "es_titular": True},
                    ).status_code,
                    201,
                )
            api.dependency_overrides[usuario_actual] = lambda: admin
            with patch.object(HuespedService, "listar_por_reserva", return_value=[huesped]):
                self.assertEqual(client.get("/api/v1/huespedes/reserva/5").status_code, 200)


if __name__ == "__main__":
    unittest.main()
