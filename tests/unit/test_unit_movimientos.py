"""Pruebas unitarias aisladas del módulo Movimientos Económicos (BE-09).

Requisitos cubiertos: RF-MOV-01, RF-MOV-02 y RF-MOV-03.
Diseño de referencia: SDD Fig. 2 (ER: relación 1..1 pago-ingreso y vínculo de reverso) y § 4.4.
"""
from __future__ import annotations

import unittest
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.configuracion.controller import usuario_actual
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, CuentaContable, Usuario
from app.configuracion.service import Conflicto, RecursoInexistente
from app.database import get_session
from app.habitaciones.service import DatosInvalidos
from app.main import create_app
from app.movimientos import service
from app.movimientos.model import GASTO, INGRESO, REVERSO, Movimiento
from app.movimientos.schema import GastoNuevo, ReversoNuevo, rechazar_vacio


def _usuario(uid: int = 3, perfil: str = CONTABILIDAD) -> Usuario:
    return Usuario(id=uid, nombre_completo="Contador", nombre_usuario="conta", clave_hash="h", perfil_codigo=perfil, activo=True)


def _movimiento(mid: int = 1, tipo: str = GASTO, importe: str = "35.00", cuenta_id: int = 2) -> Movimiento:
    return Movimiento(
        id=mid,
        tipo=tipo,
        fecha=date(2026, 12, 20),
        concepto="Compra limpieza",
        referencia="001-001-000123",
        importe=Decimal(importe),
        cuenta_id=cuenta_id,
        pago_id=10 if tipo == INGRESO else None,
        factura_id=1 if tipo == INGRESO else None,
        reserva_id=1 if tipo == INGRESO else None,
        proveedor="Limpieza SA" if tipo == GASTO else None,
        comprobante="001-001-000123" if tipo == GASTO else None,
        movimiento_original_id=None,
        motivo=None,
        usuario_id=3,
        registrado_en=datetime(2026, 12, 20, 14, 0, tzinfo=UTC),
    )


class MovimientosServiceUnitTest(unittest.TestCase):
    """Pruebas aisladas de ingresos por pago, gastos operativos y reversos."""

    def test_fecha_del_hotel_y_validador_rechazar_vacio(self) -> None:
        db = MagicMock()
        momento = datetime(2026, 12, 21, 2, 0, tzinfo=UTC)  # En America/Guayaquil (UTC-5) es 2026-12-20
        with patch("app.movimientos.service.configuracion_repository.obtener_parametros", return_value=SimpleNamespace(zona_horaria="America/Guayaquil")):
            self.assertEqual(service.fecha_del_hotel(db, momento), date(2026, 12, 20))
        with patch("app.movimientos.service.configuracion_repository.obtener_parametros", return_value=None):
            self.assertEqual(service.fecha_del_hotel(db, momento), date(2026, 12, 21))

        self.assertEqual(rechazar_vacio("texto"), "texto")
        with self.assertRaises(ValidationError):
            ReversoNuevo(motivo="   ")

    def test_rf_mov_01_registrar_ingreso_de_pago_sin_commit_y_unicidad(self) -> None:
        db = MagicMock()
        cuenta = CuentaContable(id=1, codigo="ING-01", nombre="Hospedaje", clasificacion="ingreso", activo=True)
        pago = SimpleNamespace(id=15, referencia=None, importe=Decimal("50.00"), fecha_registro=datetime(2026, 12, 20, 18, 0, tzinfo=UTC))
        factura = SimpleNamespace(id=1, numero="FAC-000001", reserva_id=7)
        usuario = _usuario(2, RECEPCIONISTA)
        db.get.return_value = SimpleNamespace(codigo_reserva="RES-00007")

        # Ingreso duplicado para el mismo pago -> Conflicto
        with (
            patch("app.movimientos.service.preparar_cuenta_para_movimiento", return_value=cuenta),
            patch("app.movimientos.service.repository.ingreso_de_pago", return_value=_movimiento(tipo=INGRESO)),
        ):
            with self.assertRaises(Conflicto):
                service.registrar_ingreso_de_pago(db, pago, factura, usuario)

        # Alta válida en efectivo genera referencia PAGO-15 y NO ejecuta commit (contrato BE-08/BE-09)
        with (
            patch("app.movimientos.service.preparar_cuenta_para_movimiento", return_value=cuenta),
            patch("app.movimientos.service.repository.ingreso_de_pago", return_value=None),
            patch("app.movimientos.service.fecha_del_hotel", return_value=date(2026, 12, 20)),
        ):
            ingreso = service.registrar_ingreso_de_pago(db, pago, factura, usuario)
            self.assertEqual(ingreso.tipo, INGRESO)
            self.assertEqual(ingreso.referencia, "PAGO-15")
            self.assertEqual(ingreso.importe, Decimal("50.00"))
            self.assertEqual(ingreso.cuenta_id, 1)
            db.flush.assert_called_once()
            db.commit.assert_not_called()

    def test_rf_mov_02_registrar_gasto_validaciones_y_comprobante_unico(self) -> None:
        db = MagicMock()
        usuario = _usuario()
        cuenta = CuentaContable(id=2, codigo="GAS-01", nombre="Limpieza", clasificacion="gasto", activo=True)
        datos = GastoNuevo(
            fecha=date(2026, 12, 20), concepto="Detergente", importe=Decimal("35.00"),
            cuenta_id=2, proveedor="Limpieza SA", comprobante="001-001-000123",
        )

        # Fecha futura rechazada -> DatosInvalidos
        with patch("app.movimientos.service.fecha_del_hotel", return_value=date(2026, 12, 19)):
            with self.assertRaises(DatosInvalidos):
                service.registrar_gasto(db, datos, usuario)

        # Comprobante duplicado -> Conflicto con ID de gasto previo
        with (
            patch("app.movimientos.service.fecha_del_hotel", return_value=date(2026, 12, 20)),
            patch("app.movimientos.service.preparar_cuenta_para_movimiento", return_value=cuenta),
            patch("app.movimientos.service.repository.buscar_gasto", return_value=_movimiento(mid=44)),
        ):
            with self.assertRaises(Conflicto) as ctx:
                service.registrar_gasto(db, datos, usuario)
            self.assertIn("44", str(ctx.exception))

        # Alta exitosa
        with (
            patch("app.movimientos.service.fecha_del_hotel", return_value=date(2026, 12, 20)),
            patch("app.movimientos.service.preparar_cuenta_para_movimiento", return_value=cuenta),
            patch("app.movimientos.service.repository.buscar_gasto", return_value=None),
        ):
            gasto = service.registrar_gasto(db, datos, usuario)
            self.assertEqual(gasto.tipo, GASTO)
            self.assertEqual(gasto.importe, Decimal("35.00"))
            db.commit.assert_called_once()

        # Colisión concurrente IntegrityError -> rollback y Conflicto
        db.reset_mock()
        db.commit.side_effect = IntegrityError("INSERT", {}, Exception("uq_gasto"))
        with (
            patch("app.movimientos.service.fecha_del_hotel", return_value=date(2026, 12, 20)),
            patch("app.movimientos.service.preparar_cuenta_para_movimiento", return_value=cuenta),
            patch("app.movimientos.service.repository.buscar_gasto", return_value=None),
        ):
            with self.assertRaises(Conflicto):
                service.registrar_gasto(db, datos, usuario)
            db.rollback.assert_called_once()

    def test_rf_mov_03_reversos_de_gasto_e_ingreso_y_bloqueos(self) -> None:
        db = MagicMock()
        usuario = _usuario()

        # Reverso de ingreso por anulación de pago: falla si no existe ingreso
        pago = SimpleNamespace(id=15)
        with patch("app.movimientos.service.repository.ingreso_de_pago", return_value=None):
            with self.assertRaises(Conflicto):
                service.registrar_reverso_de_ingreso(db, pago, "Anulación", usuario)

        # Reverso manual: inexistente (404), ingreso (409), reverso (409)
        with patch("app.movimientos.service.repository.bloquear", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.reversar_movimiento(db, 99, "Motivo", usuario)
        with patch("app.movimientos.service.repository.bloquear", return_value=_movimiento(tipo=INGRESO)):
            with self.assertRaises(Conflicto):
                service.reversar_movimiento(db, 1, "Motivo", usuario)
        with patch("app.movimientos.service.repository.bloquear", return_value=_movimiento(tipo=REVERSO)):
            with self.assertRaises(Conflicto):
                service.reversar_movimiento(db, 2, "Motivo", usuario)

        # Ya reversado previamente -> Conflicto
        gasto_orig = _movimiento(mid=5, tipo=GASTO, importe="35.00", cuenta_id=9)
        with (
            patch("app.movimientos.service.repository.bloquear", return_value=gasto_orig),
            patch("app.movimientos.service.repository.reverso_de", return_value=_movimiento(mid=6, tipo=REVERSO)),
        ):
            with self.assertRaises(Conflicto):
                service.reversar_movimiento(db, 5, "Duplicado", usuario)

        # Reverso válido: importe negativo, conserva cuenta_id original (9) aunque esté inactiva
        with (
            patch("app.movimientos.service.repository.bloquear", return_value=gasto_orig),
            patch("app.movimientos.service.repository.reverso_de", return_value=None),
            patch("app.movimientos.service.fecha_del_hotel", return_value=date(2026, 12, 20)),
        ):
            reverso = service.reversar_movimiento(db, 5, "Compra devuelta", usuario)
            self.assertEqual(reverso.tipo, REVERSO)
            self.assertEqual(reverso.importe, Decimal("-35.00"))
            self.assertEqual(reverso.cuenta_id, 9)
            self.assertEqual(reverso.movimiento_original_id, 5)
            db.commit.assert_called_once()

        # Reverso de ingreso válido (no hace commit; comparte transacción de anular_pago)
        db.reset_mock()
        ingreso_orig = _movimiento(mid=7, tipo=INGRESO, importe="50.00", cuenta_id=1)
        with (
            patch("app.movimientos.service.repository.ingreso_de_pago", return_value=ingreso_orig),
            patch("app.movimientos.service.repository.reverso_de", return_value=None),
            patch("app.movimientos.service.fecha_del_hotel", return_value=date(2026, 12, 20)),
        ):
            rev_ing = service.registrar_reverso_de_ingreso(db, pago, "Pago anulado", usuario)
            self.assertEqual(rev_ing.importe, Decimal("-50.00"))
            self.assertEqual(rev_ing.movimiento_original_id, 7)
            db.commit.assert_not_called()

    def test_consultar_y_listar_movimientos(self) -> None:
        db = MagicMock()
        with patch("app.movimientos.service.repository.buscar", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.consultar_movimiento(db, 99)
        with patch("app.movimientos.service.repository.buscar", return_value=_movimiento()):
            self.assertEqual(service.consultar_movimiento(db, 1).id, 1)

        with self.assertRaises(DatosInvalidos):
            service.listar_movimientos(db, fecha_desde=date(2026, 12, 22), fecha_hasta=date(2026, 12, 20))
        with patch("app.movimientos.service.repository.listar", return_value=[_movimiento()]):
            self.assertEqual(len(service.listar_movimientos(db, tipo=GASTO)), 1)


class MovimientosControllerUnitTest(unittest.TestCase):
    """Verifica rutas y permisos en app.movimientos.controller."""

    def test_rutas_y_permisos_movimientos(self) -> None:
        api = create_app(database_url=None)
        api.dependency_overrides[get_session] = lambda: MagicMock()
        conta = _usuario(3, CONTABILIDAD)
        admin = _usuario(1, ADMINISTRADOR)
        recep = _usuario(2, RECEPCIONISTA)
        mov = _movimiento()

        with TestClient(api) as client:
            api.dependency_overrides[usuario_actual] = lambda: recep
            self.assertEqual(client.get("/api/v1/movimientos").status_code, 403)

            api.dependency_overrides[usuario_actual] = lambda: admin
            with patch("app.movimientos.service.listar_movimientos", return_value=[mov]):
                self.assertEqual(client.get("/api/v1/movimientos").status_code, 200)
            with patch("app.movimientos.service.consultar_movimiento", return_value=mov):
                self.assertEqual(client.get("/api/v1/movimientos/1").status_code, 200)
            # Administrador no registra gastos directamente (solo contabilidad)
            self.assertEqual(
                client.post(
                    "/api/v1/movimientos/gastos",
                    json={"fecha": "2026-12-20", "concepto": "Agua", "importe": "10.00", "cuenta_id": 2, "proveedor": "P", "comprobante": "C1"},
                ).status_code,
                403,
            )

            api.dependency_overrides[usuario_actual] = lambda: conta
            with patch("app.movimientos.service.registrar_gasto", return_value=mov):
                self.assertEqual(
                    client.post(
                        "/api/v1/movimientos/gastos",
                        json={"fecha": "2026-12-20", "concepto": "Agua", "importe": "10.00", "cuenta_id": 2, "proveedor": "P", "comprobante": "C1"},
                    ).status_code,
                    201,
                )
            with patch("app.movimientos.service.reversar_movimiento", return_value=mov):
                self.assertEqual(client.post("/api/v1/movimientos/1/reverso", json={"motivo": "Corrección"}).status_code, 201)


if __name__ == "__main__":
    unittest.main()
