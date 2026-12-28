"""Pruebas unitarias aisladas de Facturación y Pagos (BE-07 y BE-08).

Requisitos cubiertos: RF-FAC-01 a RF-FAC-05 y contrato transaccional con RF-MOV-01/03.
Diseño de referencia: SDD Fig. 2 (ER), Fig. 3 (Diagrama de secuencia de un pago) y § 4.4.
"""
from __future__ import annotations

import unittest
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

from app.configuracion.controller import usuario_actual
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, Usuario
from app.configuracion.service import Conflicto, RecursoInexistente
from app.database import get_session
from app.facturacion import service
from app.facturacion.model import Factura, LineaFactura, Pago
from app.facturacion.schema import CalculoFactura, DatosFactura, DatosLinea, LineaPublica, PagoNuevo
from app.habitaciones.service import DatosInvalidos
from app.main import create_app
from app.reservas.model import CANCELADA, CONFIRMADA, Reserva


def _usuario(uid: int = 2, perfil: str = RECEPCIONISTA) -> Usuario:
    return Usuario(id=uid, nombre_completo="Operador", nombre_usuario="op", clave_hash="h", perfil_codigo=perfil, activo=True)


def _reserva(rid: int = 1, estado: str = CONFIRMADA, noches: int = 2, tarifa: str = "50.00") -> Reserva:
    return Reserva(
        id=rid,
        codigo_reserva="RES-00001",
        cliente_titular_id=10,
        habitacion_id=20,
        fecha_entrada=date(2026, 12, 20),
        fecha_salida=date(2026, 12, 22),
        noches=noches,
        tarifa_aplicada=Decimal(tarifa),
        total_estimado=Decimal(tarifa) * noches,
        estado=estado,
        usuario_registro_id=2,
        fecha_registro=datetime(2026, 12, 19, 12, 0, tzinfo=UTC),
    )


def _factura(fid: int = 1, total: str = "126.50", saldo: str = "126.50", estado: str = "emitida") -> Factura:
    res = _reserva()
    return Factura(
        id=fid,
        numero="FAC-000001",
        reserva_id=res.id,
        reserva=res,
        subtotal=Decimal("110.00"),
        impuesto_porcentaje=Decimal("15.00"),
        impuesto=Decimal("16.50"),
        total=Decimal(total),
        saldo=Decimal(saldo),
        moneda="USD",
        estado=estado,
        usuario_emision_id=2,
        fecha_emision=datetime(2026, 12, 20, 14, 0, tzinfo=UTC),
        lineas=[
            LineaFactura(id=1, factura_id=fid, concepto="Hospedaje", cantidad=2, precio_unitario=Decimal("50.00")),
            LineaFactura(id=2, factura_id=fid, concepto="Desayuno", cantidad=1, precio_unitario=Decimal("10.00")),
        ],
    )


class FacturacionServiceUnitTest(unittest.TestCase):
    """Pruebas aisladas del ciclo de facturas y pagos (SDD Fig. 3)."""

    def test_rf_fac_01_02_propiedades_modelo_y_calculo_totales(self) -> None:
        f_pend = _factura(total="126.50", saldo="126.50")
        f_parc = _factura(total="126.50", saldo="76.50")
        f_paga = _factura(total="126.50", saldo="0.00")
        self.assertEqual(f_pend.estado_pago, "pendiente")
        self.assertEqual(f_parc.estado_pago, "parcial")
        self.assertEqual(f_paga.estado_pago, "pagada")
        self.assertEqual(f_pend.cliente_titular_id, 10)
        self.assertEqual(f_pend.habitacion_id, 20)
        self.assertEqual(f_pend.lineas[0].subtotal, Decimal("100.00"))

        # Caso de referencia del proyecto: 2 noches a 50.00 + desayuno 10.00 + 15% IVA = 126.50
        datos = DatosFactura(lineas_adicionales=[DatosLinea(concepto="Desayuno", cantidad=1, precio_unitario=Decimal("10.00"))])
        calculo = service.calcular_totales(_reserva(), datos, Decimal("15.00"), "USD")
        self.assertEqual(calculo.subtotal, Decimal("110.00"))
        self.assertEqual(calculo.impuesto, Decimal("16.50"))
        self.assertEqual(calculo.total, Decimal("126.50"))
        self.assertEqual(len(calculo.lineas), 2)

        # Total superior al límite permitido -> DatosInvalidos
        datos_excesivos = DatosFactura(
            lineas_adicionales=[DatosLinea(concepto="Evento", cantidad=100000, precio_unitario=Decimal("200000.00"))]
        )
        with self.assertRaises(DatosInvalidos):
            service.calcular_totales(_reserva(), datos_excesivos, Decimal("15.00"), "USD")

    def test_rf_fac_01_verificar_reserva_calcular_y_emitir_factura(self) -> None:
        db = MagicMock()
        usuario = _usuario()
        reserva = _reserva()
        params = SimpleNamespace(impuesto=Decimal("15.00"), moneda="USD")

        with self.assertRaises(RecursoInexistente):
            service.verificar_reserva(db, None)
        with self.assertRaises(Conflicto):
            service.verificar_reserva(db, _reserva(estado=CANCELADA))
        with patch("app.facturacion.service.repository.factura_vigente", return_value=_factura()):
            with self.assertRaises(Conflicto):
                service.verificar_reserva(db, reserva)

        # Cálculo previo
        db.get.return_value = reserva
        with (
            patch("app.facturacion.service.repository.factura_vigente", return_value=None),
            patch("app.facturacion.service.consultar_parametros", return_value=params),
        ):
            calc = service.calcular_factura(db, 1, DatosFactura())
            self.assertEqual(calc.total, Decimal("115.00"))

        # Emisión de factura
        with (
            patch("app.facturacion.service.repository.bloquear_reserva", return_value=reserva),
            patch("app.facturacion.service.repository.factura_vigente", return_value=None),
            patch("app.facturacion.service.preparar_operacion_monetaria", return_value=params),
            patch("app.facturacion.service.repository.siguiente_numero", return_value="FAC-000001"),
        ):
            datos = DatosFactura(lineas_adicionales=[DatosLinea(concepto="Desayuno", cantidad=1, precio_unitario=Decimal("10.00"))])
            emitida = service.emitir_factura(db, 1, datos, usuario)
            self.assertEqual(emitida.numero, "FAC-000001")
            self.assertEqual(emitida.total, Decimal("126.50"))
            self.assertEqual(emitida.saldo, Decimal("126.50"))
            self.assertEqual(emitida.estado, "emitida")
            db.add.assert_called_once_with(emitida)
            db.commit.assert_called_once()

        with patch("app.facturacion.service.repository.listar", return_value=[_factura()]):
            self.assertEqual(len(service.listar_facturas(db)), 1)

    def test_rf_fac_03_anular_factura_reglas(self) -> None:
        db = MagicMock()
        admin = _usuario(1, ADMINISTRADOR)

        with patch("app.facturacion.service.repository.bloquear_factura", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.anular_factura(db, 99, "Error", admin)

        with patch("app.facturacion.service.repository.bloquear_factura", return_value=_factura(estado="anulada")):
            with self.assertRaises(Conflicto):
                service.anular_factura(db, 1, "Error", admin)

        pago_vigente = SimpleNamespace(estado="vigente")
        with (
            patch("app.facturacion.service.repository.bloquear_factura", return_value=_factura()),
            patch("app.facturacion.service.repository.pagos_factura", return_value=[pago_vigente]),
        ):
            with self.assertRaises(Conflicto):
                service.anular_factura(db, 1, "Error", admin)

        factura = _factura()
        with (
            patch("app.facturacion.service.repository.bloquear_factura", return_value=factura),
            patch("app.facturacion.service.repository.pagos_factura", return_value=[SimpleNamespace(estado="anulado")]),
        ):
            anulada = service.anular_factura(db, 1, "Error de emisión", admin)
            self.assertEqual(anulada.estado, "anulada")
            self.assertEqual(anulada.motivo_anulacion, "Error de emisión")
            self.assertEqual(anulada.usuario_anulacion_id, admin.id)
            db.commit.assert_called_once()

    def test_rf_fac_04_registrar_pago_parcial_rechazos_y_atomicidad(self) -> None:
        db = MagicMock()
        recep = _usuario(2, RECEPCIONISTA)

        # Factura inexistente o anulada
        with patch("app.facturacion.service.repository.bloquear_factura", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.registrar_pago(db, 99, PagoNuevo(forma_pago="efectivo", importe=Decimal("10.00")), recep)
        with patch("app.facturacion.service.repository.bloquear_factura", return_value=_factura(estado="anulada")):
            with self.assertRaises(Conflicto):
                service.registrar_pago(db, 1, PagoNuevo(forma_pago="efectivo", importe=Decimal("10.00")), recep)

        # Importe <= 0 y sobrepago (SDD Fig. 3 / RF-FAC-04)
        with patch("app.facturacion.service.repository.bloquear_factura", return_value=_factura(saldo="126.50")):
            with self.assertRaises(DatosInvalidos):
                service.registrar_pago(db, 1, PagoNuevo(forma_pago="efectivo", importe=Decimal("0.00")), recep)
            with self.assertRaises(Conflicto) as ctx:
                service.registrar_pago(db, 1, PagoNuevo(forma_pago="efectivo", importe=Decimal("130.00")), recep)
            self.assertIn("126.50", str(ctx.exception))

            # Tarjeta sin referencia
            with self.assertRaises(Conflicto):
                service.registrar_pago(db, 1, PagoNuevo(forma_pago="tarjeta", referencia=None, importe=Decimal("50.00")), recep)

            # Referencia duplicada detectada previamente
            with patch("app.facturacion.service.repository.buscar_referencia", return_value=7):
                with self.assertRaises(Conflicto) as ctx_ref:
                    service.registrar_pago(
                        db, 1, PagoNuevo(forma_pago="tarjeta", referencia="TX-001", importe=Decimal("50.00")), recep
                    )
                self.assertIn("7", str(ctx_ref.exception))

        # Cobro parcial válido: 126.50 - 50.00 = 76.50 + genera ingreso en la misma transacción
        factura = _factura(total="126.50", saldo="126.50")
        with (
            patch("app.facturacion.service.repository.bloquear_factura", return_value=factura),
            patch("app.facturacion.service.repository.buscar_referencia", return_value=None),
            patch("app.facturacion.service.registrar_ingreso_de_pago") as reg_ingreso,
        ):
            pago = service.registrar_pago(
                db, 1, PagoNuevo(forma_pago="tarjeta", referencia="TX-001", importe=Decimal("50.00")), recep
            )
            self.assertEqual(pago.importe, Decimal("50.00"))
            self.assertEqual(factura.saldo, Decimal("76.50"))
            self.assertEqual(factura.estado_pago, "parcial")
            db.flush.assert_called_once()
            reg_ingreso.assert_called_once_with(db, pago, factura, recep)
            db.commit.assert_called_once()

        # Colisión concurrente uq_pago_referencia -> rollback y Conflicto
        db.reset_mock()
        orig = SimpleNamespace(diag=SimpleNamespace(constraint_name="uq_pago_referencia"))
        db.flush.side_effect = IntegrityError("INSERT", {}, orig)
        with (
            patch("app.facturacion.service.repository.bloquear_factura", return_value=_factura(saldo="76.50")),
            patch("app.facturacion.service.repository.buscar_referencia", side_effect=[None, 12]),
        ):
            with self.assertRaises(Conflicto) as ctx_conc:
                service.registrar_pago(
                    db, 1, PagoNuevo(forma_pago="tarjeta", referencia="TX-001", importe=Decimal("20.00")), recep
                )
            self.assertIn("12", str(ctx_conc.exception))
            db.rollback.assert_called_once()

    def test_rf_fac_05_anular_pago_restaura_saldo_y_reversa_ingreso(self) -> None:
        db = MagicMock()
        admin = _usuario(1, ADMINISTRADOR)
        factura = _factura(total="126.50", saldo="76.50")
        pago = Pago(
            id=15, factura_id=1, forma_pago="tarjeta", referencia="TX-001",
            importe=Decimal("50.00"), estado="vigente", usuario_registro_id=2,
            fecha_registro=datetime(2026, 12, 20, 15, 0, tzinfo=UTC),
        )

        # Factura inexistente
        with patch("app.facturacion.service.repository.bloquear_factura", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.anular_pago(db, 99, 15, "Motivo", admin)

        # Pago inexistente o perteneciente a otra factura
        db.get.return_value = None
        with patch("app.facturacion.service.repository.bloquear_factura", return_value=factura):
            with self.assertRaises(RecursoInexistente):
                service.anular_pago(db, 1, 99, "Motivo", admin)

        # Pago ya anulado
        db.get.return_value = SimpleNamespace(id=15, factura_id=1, estado="anulado")
        with patch("app.facturacion.service.repository.bloquear_factura", return_value=factura):
            with self.assertRaises(Conflicto):
                service.anular_pago(db, 1, 15, "Motivo", admin)

        # Anulación válida restaura saldo de 76.50 -> 126.50 y registra reverso
        db.get.return_value = pago
        with (
            patch("app.facturacion.service.repository.bloquear_factura", return_value=factura),
            patch("app.facturacion.service.registrar_reverso_de_ingreso") as reg_reverso,
        ):
            anulado = service.anular_pago(db, 1, 15, "Cobro duplicado", admin)
            self.assertEqual(anulado.estado, "anulado")
            self.assertEqual(factura.saldo, Decimal("126.50"))
            self.assertEqual(factura.estado_pago, "pendiente")
            reg_reverso.assert_called_once_with(db, pago, "Cobro duplicado", admin)
            db.commit.assert_called_once()


class FacturacionControllerUnitTest(unittest.TestCase):
    """Verifica rutas y permisos de app.facturacion.controller."""

    def test_rutas_y_permisos_facturacion(self) -> None:
        api = create_app(database_url=None)
        api.dependency_overrides[get_session] = lambda: MagicMock()
        recep = _usuario(2, RECEPCIONISTA)
        admin = _usuario(1, ADMINISTRADOR)
        conta = _usuario(3, CONTABILIDAD)
        factura = _factura()
        pago = Pago(
            id=15, factura_id=1, forma_pago="tarjeta", referencia="TX-001",
            importe=Decimal("50.00"), estado="vigente", usuario_registro_id=2,
            fecha_registro=datetime(2026, 12, 20, 15, 0, tzinfo=UTC),
        )
        calculo = CalculoFactura(
            reserva_id=1, cliente_titular_id=10, habitacion_id=20,
            lineas=[LineaPublica(concepto="Hospedaje", cantidad=2, precio_unitario=Decimal("50.00"), subtotal=Decimal("100.00"))],
            subtotal=Decimal("100.00"), impuesto_porcentaje=Decimal("15.00"),
            impuesto=Decimal("15.00"), total=Decimal("115.00"), moneda="USD",
        )

        with TestClient(api) as client:
            api.dependency_overrides[usuario_actual] = lambda: conta
            with patch("app.facturacion.service.listar_facturas", return_value=[factura]):
                self.assertEqual(client.get("/api/v1/facturas").status_code, 200)
            # Contabilidad no puede emitir facturas (403)
            self.assertEqual(client.post("/api/v1/reservas/1/factura").status_code, 403)

            api.dependency_overrides[usuario_actual] = lambda: recep
            with patch("app.facturacion.service.calcular_factura", return_value=calculo):
                self.assertEqual(client.post("/api/v1/reservas/1/factura/calcular").status_code, 200)
            with patch("app.facturacion.service.emitir_factura", return_value=factura):
                self.assertEqual(client.post("/api/v1/reservas/1/factura").status_code, 201)
            with patch("app.facturacion.service.registrar_pago", return_value=pago):
                self.assertEqual(
                    client.post("/api/v1/facturas/1/pagos", json={"forma_pago": "tarjeta", "referencia": "TX-001", "importe": "50.00"}).status_code,
                    201,
                )
            # Recepción no puede anular facturas ni pagos (solo administrador)
            self.assertEqual(client.post("/api/v1/facturas/1/anular", json={"motivo": "Error"}).status_code, 403)

            api.dependency_overrides[usuario_actual] = lambda: admin
            with patch("app.facturacion.service.anular_factura", return_value=factura):
                self.assertEqual(client.post("/api/v1/facturas/1/anular", json={"motivo": "Error"}).status_code, 200)
            with patch("app.facturacion.service.anular_pago", return_value=pago):
                self.assertEqual(client.post("/api/v1/facturas/1/pagos/15/anular", json={"motivo": "Error"}).status_code, 200)


if __name__ == "__main__":
    unittest.main()
