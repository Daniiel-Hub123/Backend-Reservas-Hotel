"""Pruebas unitarias aisladas de Reservas y Estadías (BE-04).

Requisitos cubiertos: RF-RES-03, RF-RES-04 y RF-RES-05.
Diseño de referencia: SDD Fig. 1 (Diagrama de clases), Fig. 4 (Diagrama de estados) y § 4.4.
"""
from __future__ import annotations

import unittest
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.clientes.model import Cliente
from app.configuracion.controller import usuario_actual
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, Usuario
from app.configuracion.service import Conflicto, RecursoInexistente
from app.database import get_session
from app.habitaciones.model import HABILITADA, MANTENIMIENTO, Habitacion
from app.habitaciones.service import DatosInvalidos
from app.main import create_app
from app.reservas import repository, service
from app.reservas.model import CANCELADA, CONFIRMADA, EN_CURSO, FINALIZADA, Reserva
from app.reservas.schema import CancelacionReserva, DatosReserva, ReservaPublica


def _usuario(uid: int = 2, perfil: str = RECEPCIONISTA) -> Usuario:
    return Usuario(
        id=uid,
        nombre_completo="Operador Hotel",
        nombre_usuario="operador",
        clave_hash="hash",
        perfil_codigo=perfil,
        activo=True,
    )


def _habitacion(hid: int = 1, numero: str = "102", tarifa: str = "50.00", estado: str = HABILITADA) -> Habitacion:
    return Habitacion(
        id=hid,
        numero=numero,
        tipo="Doble",
        capacidad_maxima=2,
        tarifa_noche=Decimal(tarifa),
        estado_operativo=estado,
    )


def _reserva(
    rid: int = 1,
    codigo: str = "RES-0001",
    estado: str = CONFIRMADA,
    entrada: date = date(2026, 12, 15),
    salida: date = date(2026, 12, 17),
    tarifa: str = "50.00",
) -> Reserva:
    noches = (salida - entrada).days
    tarifa_dec = Decimal(tarifa)
    return Reserva(
        id=rid,
        codigo_reserva=codigo,
        cliente_titular_id=1,
        habitacion_id=1,
        fecha_entrada=entrada,
        fecha_salida=salida,
        noches=noches,
        tarifa_aplicada=tarifa_dec,
        total_estimado=tarifa_dec * noches,
        estado=estado,
        usuario_registro_id=2,
        fecha_registro=datetime(2026, 12, 10, 15, 0, tzinfo=UTC),
    )


class ReservasModelYSchemaUnitTest(unittest.TestCase):
    """Pruebas unitarias de Reserva y esquemas Pydantic de app.reservas."""

    def test_rf_res_03_modelo_reserva_detecta_solapamiento(self) -> None:
        res = _reserva(entrada=date(2026, 12, 10), salida=date(2026, 12, 12))
        self.assertFalse(res.se_solapa_con(date(2026, 12, 12), date(2026, 12, 14)))
        self.assertFalse(res.se_solapa_con(date(2026, 12, 8), date(2026, 12, 10)))
        self.assertTrue(res.se_solapa_con(date(2026, 12, 11), date(2026, 12, 13)))

    def test_rf_res_04_esquemas_motivo_y_normalizacion_utc(self) -> None:
        self.assertEqual(CancelacionReserva(motivo="  Solicitud del cliente  ").motivo, "Solicitud del cliente")
        for invalido in ("", "   ", "Motivo\x00nulo"):
            with self.assertRaises(ValidationError):
                CancelacionReserva(motivo=invalido)

        with self.assertRaises(ValidationError):
            DatosReserva(
                cliente_titular_id=0,
                habitacion_id=1,
                fecha_entrada=date(2026, 12, 15),
                fecha_salida=date(2026, 12, 17),
            )

        # Normalización a UTC para fechas con offset local, sin zona y None
        ecuador = timezone(timedelta(hours=-5))
        res = _reserva()
        res.fecha_registro = datetime(2026, 12, 18, 10, 45, tzinfo=ecuador)
        res.fecha_cancelacion = datetime(2026, 12, 18, 12, 0)
        publica = ReservaPublica.model_validate(res)
        self.assertEqual(publica.fecha_registro, datetime(2026, 12, 18, 15, 45, tzinfo=UTC))
        self.assertEqual(publica.fecha_cancelacion, datetime(2026, 12, 18, 12, 0, tzinfo=UTC))

        res_sin_cancel = _reserva()
        res_sin_cancel.fecha_cancelacion = None
        self.assertIsNone(ReservaPublica.model_validate(res_sin_cancel).fecha_cancelacion)


class ReservasRepositoryUnitTest(unittest.TestCase):
    """Pruebas unitarias aisladas de app.reservas.repository."""

    def test_consultas_bloqueos_y_secuencia_de_reservas(self) -> None:
        db = MagicMock()
        res = _reserva()

        db.execute.return_value.scalar_one.return_value = 12
        self.assertEqual(repository.siguiente_codigo_reserva(db), "RES-0012")

        db.get.return_value = res
        self.assertEqual(repository.buscar_reserva(db, 1), res)
        self.assertEqual(repository.bloquear_reserva(db, 1), res)
        db.get.assert_called_with(Reserva, 1, populate_existing=True, with_for_update=True)

        db.scalars.return_value = [res]
        self.assertEqual(repository.listar_reservas(db), [res])
        self.assertEqual(
            repository.listar_reservas(
                db,
                cliente_titular_id=1,
                habitacion_id=1,
                estado=CONFIRMADA,
                fecha_desde=date(2026, 12, 10),
                fecha_hasta=date(2026, 12, 20),
            ),
            [res],
        )

        db.scalar.return_value = res
        self.assertEqual(
            repository.buscar_solapamiento_vigente(db, 1, date(2026, 12, 16), date(2026, 12, 18)),
            res,
        )

        db.scalars.return_value = [1, 2]
        self.assertEqual(
            repository.listar_habitaciones_ocupadas_en_rango(db, date(2026, 12, 15), date(2026, 12, 17)),
            {1, 2},
        )

        db.scalars.return_value = ["RES-0001"]
        self.assertEqual(
            repository.listar_codigos_reservas_vigentes_desde(db, 1, date(2026, 12, 10)),
            ["RES-0001"],
        )


class ReservasServiceUnitTest(unittest.TestCase):
    """Pruebas unitarias de las reglas de negocio de RF-RES-03, RF-RES-04 y RF-RES-05."""

    def test_integraciones_y_consultas_de_reservas(self) -> None:
        db = MagicMock()
        res = _reserva()

        db.get.return_value = MagicMock()
        self.assertTrue(service.verificar_cliente_existe(db, 1))
        db.get.assert_called_with(Cliente, 1, with_for_update=True)
        db.get.return_value = None
        self.assertFalse(service.verificar_cliente_existe(db, 99))

        with patch("app.facturacion.repository.factura_vigente", return_value=object()):
            self.assertTrue(service.tiene_factura_vigente(db, 1))
        with patch("app.facturacion.repository.factura_vigente", return_value=None):
            self.assertFalse(service.tiene_factura_vigente(db, 1))

        with patch("app.reservas.service.HuespedRepository") as mock_huesped_repo:
            mock_huesped_repo.return_value.contar_por_reserva.return_value = 2
            self.assertEqual(service.contar_huespedes_reserva(db, 1), 2)

        with self.assertRaises(DatosInvalidos):
            service.listar_reservas(db, fecha_desde=date(2026, 12, 20), fecha_hasta=date(2026, 12, 10))
        with patch("app.reservas.service.repository.listar_reservas", return_value=[res]):
            self.assertEqual(service.listar_reservas(db, estado=CONFIRMADA), [res])

        with patch("app.reservas.service.repository.buscar_reserva", return_value=res):
            self.assertEqual(service.consultar_reserva(db, 1), res)
        with patch("app.reservas.service.repository.buscar_reserva", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.consultar_reserva(db, 999)

    def test_rf_res_03_crear_reserva_validaciones_bloqueo_y_calculos(self) -> None:
        db = MagicMock()
        recep = _usuario(2, RECEPCIONISTA)
        datos = DatosReserva(
            cliente_titular_id=1,
            habitacion_id=1,
            fecha_entrada=date(2026, 12, 15),
            fecha_salida=date(2026, 12, 17),
        )

        # Cliente inexistente -> 404
        with patch("app.reservas.service.verificar_cliente_existe", return_value=False):
            with self.assertRaises(RecursoInexistente):
                service.crear_reserva(db, datos, recep)

        # Fechas inválidas (entrada pasada o salida <= entrada) -> 422
        with (
            patch("app.reservas.service.verificar_cliente_existe", return_value=True),
            patch("app.reservas.service.habitaciones_service.fecha_actual_hotel", return_value=date(2026, 12, 16)),
        ):
            with self.assertRaises(DatosInvalidos):
                service.crear_reserva(db, datos, recep)

        datos_rango_invalido = DatosReserva(
            cliente_titular_id=1,
            habitacion_id=1,
            fecha_entrada=date(2026, 12, 15),
            fecha_salida=date(2026, 12, 15),
        )
        with (
            patch("app.reservas.service.verificar_cliente_existe", return_value=True),
            patch("app.reservas.service.habitaciones_service.fecha_actual_hotel", return_value=date(2026, 12, 10)),
        ):
            with self.assertRaises(DatosInvalidos):
                service.crear_reserva(db, datos_rango_invalido, recep)

        # Habitación inexistente, en mantenimiento o con solapamiento vigente
        with (
            patch("app.reservas.service.verificar_cliente_existe", return_value=True),
            patch("app.reservas.service.habitaciones_service.fecha_actual_hotel", return_value=date(2026, 12, 10)),
        ):
            with patch("app.reservas.service.habitaciones_repository.bloquear_habitacion", return_value=None):
                with self.assertRaises(RecursoInexistente):
                    service.crear_reserva(db, datos, recep)

            with patch(
                "app.reservas.service.habitaciones_repository.bloquear_habitacion",
                return_value=_habitacion(estado=MANTENIMIENTO),
            ):
                with self.assertRaises(Conflicto):
                    service.crear_reserva(db, datos, recep)

            with (
                patch(
                    "app.reservas.service.habitaciones_repository.bloquear_habitacion",
                    return_value=_habitacion(estado=HABILITADA),
                ),
                patch(
                    "app.reservas.service.repository.buscar_solapamiento_vigente",
                    return_value=_reserva(codigo="RES-0001"),
                ),
            ):
                with self.assertRaises(Conflicto) as ctx:
                    service.crear_reserva(db, datos, recep)
                self.assertIn("RES-0001", str(ctx.exception))

            # Caso válido de la SRS: 2 noches x 50.00 = 100.00, estado confirmada
            with (
                patch(
                    "app.reservas.service.habitaciones_repository.bloquear_habitacion",
                    return_value=_habitacion(numero="102", tarifa="50.00"),
                ),
                patch("app.reservas.service.repository.buscar_solapamiento_vigente", return_value=None),
                patch("app.reservas.service.repository.siguiente_codigo_reserva", return_value="RES-0001"),
            ):
                creada = service.crear_reserva(db, datos, recep)
                self.assertEqual(creada.codigo_reserva, "RES-0001")
                self.assertEqual(creada.estado, CONFIRMADA)
                self.assertEqual(creada.noches, 2)
                self.assertEqual(creada.tarifa_aplicada, Decimal("50.00"))
                self.assertEqual(creada.total_estimado, Decimal("100.00"))
                self.assertEqual(creada.usuario_registro_id, recep.id)
                db.add.assert_called_once_with(creada)
                db.commit.assert_called_once()

    def test_rf_res_04_cancelar_reserva_reglas_y_auditoria(self) -> None:
        db = MagicMock()
        admin = _usuario(1, ADMINISTRADOR)

        with patch("app.reservas.service.repository.bloquear_reserva", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.cancelar_reserva(db, 99, "Motivo", admin)

        with patch("app.reservas.service.repository.bloquear_reserva", return_value=_reserva(estado=EN_CURSO)):
            with self.assertRaises(Conflicto):
                service.cancelar_reserva(db, 1, "Motivo", admin)

        with (
            patch("app.reservas.service.repository.bloquear_reserva", return_value=_reserva(estado=CONFIRMADA)),
            patch("app.reservas.service.tiene_factura_vigente", return_value=True),
        ):
            with self.assertRaises(Conflicto) as ctx:
                service.cancelar_reserva(db, 1, "Motivo", admin)
            self.assertIn("factura emitida vigente", str(ctx.exception))

        res = _reserva(estado=CONFIRMADA)
        with (
            patch("app.reservas.service.repository.bloquear_reserva", return_value=res),
            patch("app.reservas.service.tiene_factura_vigente", return_value=False),
        ):
            cancelada = service.cancelar_reserva(db, 1, "Solicitud del cliente", admin)
            self.assertEqual(cancelada.estado, CANCELADA)
            self.assertEqual(cancelada.motivo_cancelacion, "Solicitud del cliente")
            self.assertEqual(cancelada.usuario_cancelacion_id, admin.id)
            self.assertIsNotNone(cancelada.fecha_cancelacion)
            db.commit.assert_called_once()

    def test_rf_res_05_check_in_y_check_out_transiciones_de_estado(self) -> None:
        db = MagicMock()

        # Check-in: inexistente, estado != confirmada, sin huéspedes vinculados
        with patch("app.reservas.service.repository.bloquear_reserva", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.registrar_check_in(db, 99)

        with patch("app.reservas.service.repository.bloquear_reserva", return_value=_reserva(estado=CANCELADA)):
            with self.assertRaises(Conflicto):
                service.registrar_check_in(db, 1)

        with (
            patch("app.reservas.service.repository.bloquear_reserva", return_value=_reserva(estado=CONFIRMADA)),
            patch("app.reservas.service.contar_huespedes_reserva", return_value=0),
        ):
            with self.assertRaises(Conflicto) as ctx:
                service.registrar_check_in(db, 1)
            self.assertIn("huésped vinculado", str(ctx.exception))

        # Check-in válido: pasa a en_curso y guarda fecha_check_in
        res = _reserva(estado=CONFIRMADA)
        with (
            patch("app.reservas.service.repository.bloquear_reserva", return_value=res),
            patch("app.reservas.service.contar_huespedes_reserva", return_value=1),
            patch("app.reservas.service.habitaciones_service.fecha_actual_hotel", return_value=date(2026, 12, 15)),
        ):
            en_curso = service.registrar_check_in(db, 1)
            self.assertEqual(en_curso.estado, EN_CURSO)
            self.assertEqual(en_curso.fecha_check_in, date(2026, 12, 15))
            db.commit.assert_called_once()

        # Check-out: inexistente, estado != en_curso, y transición válida a finalizada
        db.reset_mock()
        with patch("app.reservas.service.repository.bloquear_reserva", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.registrar_check_out(db, 99)

        with patch("app.reservas.service.repository.bloquear_reserva", return_value=_reserva(estado=CONFIRMADA)):
            with self.assertRaises(Conflicto):
                service.registrar_check_out(db, 1)

        res_curso = _reserva(estado=EN_CURSO)
        with (
            patch("app.reservas.service.repository.bloquear_reserva", return_value=res_curso),
            patch("app.reservas.service.habitaciones_service.fecha_actual_hotel", return_value=date(2026, 12, 17)),
        ):
            finalizada = service.registrar_check_out(db, 1)
            self.assertEqual(finalizada.estado, FINALIZADA)
            self.assertEqual(finalizada.fecha_check_out, date(2026, 12, 17))
            db.commit.assert_called_once()


class ReservasControllerUnitTest(unittest.TestCase):
    """Verifica rutas, respuestas y control de perfiles de app.reservas.controller."""

    def test_rutas_y_permisos_de_reservas(self) -> None:
        api = create_app(database_url=None)
        api.dependency_overrides[get_session] = lambda: MagicMock()
        admin = _usuario(1, ADMINISTRADOR)
        recep = _usuario(2, RECEPCIONISTA)
        conta = _usuario(3, CONTABILIDAD)
        res = _reserva()
        payload = {
            "cliente_titular_id": 1,
            "habitacion_id": 1,
            "fecha_entrada": "2026-12-15",
            "fecha_salida": "2026-12-17",
        }

        with TestClient(api) as client:
            # Contabilidad solo puede consultar (403 en crear y cancelar)
            api.dependency_overrides[usuario_actual] = lambda: conta
            with patch("app.reservas.service.listar_reservas", return_value=[res]):
                self.assertEqual(client.get("/api/v1/reservas").status_code, 200)
            with patch("app.reservas.service.consultar_reserva", return_value=res):
                self.assertEqual(client.get("/api/v1/reservas/1").status_code, 200)
            self.assertEqual(client.post("/api/v1/reservas", json=payload).status_code, 403)
            self.assertEqual(client.post("/api/v1/reservas/1/cancelar", json={"motivo": "Error"}).status_code, 403)

            # Administrador puede cancelar, pero no crear ni hacer check-in/check-out
            api.dependency_overrides[usuario_actual] = lambda: admin
            self.assertEqual(client.post("/api/v1/reservas", json=payload).status_code, 403)
            self.assertEqual(client.post("/api/v1/reservas/1/check-in").status_code, 403)
            self.assertEqual(client.post("/api/v1/reservas/1/check-out").status_code, 403)
            with patch("app.reservas.service.cancelar_reserva", return_value=_reserva(estado=CANCELADA)):
                cancelada = client.post("/api/v1/reservas/1/cancelar", json={"motivo": "Solicitud del cliente"})
                self.assertEqual(cancelada.status_code, 200)
                self.assertEqual(cancelada.json()["estado"], CANCELADA)

            # Recepcionista puede crear, cancelar, registrar check-in y check-out
            api.dependency_overrides[usuario_actual] = lambda: recep
            with patch("app.reservas.service.crear_reserva", return_value=res):
                creada = client.post("/api/v1/reservas", json=payload)
                self.assertEqual(creada.status_code, 201)
                self.assertEqual(creada.json()["codigo_reserva"], "RES-0001")

            with patch("app.reservas.service.registrar_check_in", return_value=_reserva(estado=EN_CURSO)):
                en_curso = client.post("/api/v1/reservas/1/check-in")
                self.assertEqual(en_curso.status_code, 200)
                self.assertEqual(en_curso.json()["estado"], EN_CURSO)

            with patch("app.reservas.service.registrar_check_out", return_value=_reserva(estado=FINALIZADA)):
                finalizada = client.post("/api/v1/reservas/1/check-out")
                self.assertEqual(finalizada.status_code, 200)
                self.assertEqual(finalizada.json()["estado"], FINALIZADA)

            # Motivo vacío en cancelación -> 422 con mensaje en español
            motivo_vacio = client.post("/api/v1/reservas/1/cancelar", json={"motivo": "   "})
            self.assertEqual(motivo_vacio.status_code, 422)
            self.assertIn("motivo de la cancelación", motivo_vacio.json()["detail"][0]["msg"])


if __name__ == "__main__":
    unittest.main()
