"""Pruebas unitarias aisladas del módulo Reportes (BE-10).

Requisitos cubiertos: RF-REP-01 (Libro diario), RF-REP-02 (Registro de huéspedes) y RF-REP-03 (Ocupación).
Diseño de referencia: SDD §§ 4.1 y 4.2 (consultas de solo lectura sobre movimientos, estadías e historial).
"""
from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from app.configuracion.controller import usuario_actual
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, Usuario
from app.configuracion.service import Conflicto, RecursoInexistente
from app.database import get_session
from app.habitaciones.model import HABILITADA, MANTENIMIENTO
from app.habitaciones.service import DatosInvalidos
from app.main import create_app
from app.movimientos.model import GASTO, INGRESO, REVERSO
from app.reportes import service
from app.reportes.schema import LibroDiario, RegistroHuespedes, ReporteOcupacion


def _usuario(uid: int = 1, perfil: str = ADMINISTRADOR) -> Usuario:
    return Usuario(id=uid, nombre_completo="Admin", nombre_usuario="admin", clave_hash="h", perfil_codigo=perfil, activo=True)


class ReportesServiceUnitTest(unittest.TestCase):
    """Pruebas aisladas de cálculos y reglas de negocio en app.reportes.service."""

    def test_validar_rango_y_porcentaje(self) -> None:
        service.validar_rango(date(2026, 12, 1), date(2026, 12, 1))
        with self.assertRaises(DatosInvalidos):
            service.validar_rango(date(2026, 12, 10), date(2026, 12, 5))

        self.assertEqual(service.porcentaje(0, 0), Decimal("0.00"))
        # Criterio de aceptación explícito de RF-REP-03: 30 de 50 noches = 60 %
        self.assertEqual(service.porcentaje(30, 50), Decimal("60.00"))

    def test_rf_rep_01_libro_diario_debe_haber_reversos_y_vacio(self) -> None:
        db = MagicMock()
        cuenta_ing = SimpleNamespace(codigo="ING-01", nombre="Hospedaje")
        cuenta_gas = SimpleNamespace(codigo="GAS-01", nombre="Limpieza")
        user = SimpleNamespace(nombre_completo="Contabilidad")

        filas = [
            (SimpleNamespace(id=1, fecha=date(2026, 12, 20), tipo=INGRESO, referencia="TX-1", concepto="Pago 1", importe=Decimal("100.00")), cuenta_ing, user, None),
            (SimpleNamespace(id=2, fecha=date(2026, 12, 20), tipo=GASTO, referencia="C-1", concepto="Limpieza", importe=Decimal("30.00")), cuenta_gas, user, None),
            # Reverso de ingreso va al DEBE
            (SimpleNamespace(id=3, fecha=date(2026, 12, 20), tipo=REVERSO, referencia="TX-1", concepto="Rev Pago 1", importe=Decimal("-20.00")), cuenta_ing, user, INGRESO),
            # Reverso de gasto va al HABER
            (SimpleNamespace(id=4, fecha=date(2026, 12, 20), tipo=REVERSO, referencia="C-1", concepto="Rev Limpieza", importe=Decimal("-10.00")), cuenta_gas, user, GASTO),
        ]
        with patch("app.reportes.service.repository.movimientos_del_periodo", return_value=filas):
            libro = service.libro_diario(db, date(2026, 12, 20), date(2026, 12, 20))
            self.assertEqual(libro.total_haber, Decimal("110.00"))  # 100 + 10
            self.assertEqual(libro.total_debe, Decimal("50.00"))    # 30 + 20
            self.assertEqual(libro.resultado_neto, Decimal("60.00"))
            self.assertIsNone(libro.mensaje)

        # Período sin movimientos
        with patch("app.reportes.service.repository.movimientos_del_periodo", return_value=[]):
            vacio = service.libro_diario(db, date(2026, 12, 1), date(2026, 12, 2))
            self.assertEqual(vacio.mensaje, service.MENSAJE_SIN_MOVIMIENTOS)
            self.assertEqual(vacio.resultado_neto, Decimal("0.00"))

    def test_rf_rep_02_registro_huespedes_filtros_y_mensajes(self) -> None:
        db = MagicMock()

        # Habitación inexistente -> 404
        with patch("app.reportes.service.habitaciones_repository.buscar_por_numero", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.registro_huespedes(db, None, None, "999")

        # Habitación existente pero sin registros -> mensaje específico de RF-REP-02
        hab = SimpleNamespace(id=1, numero="101")
        with (
            patch("app.reportes.service.habitaciones_repository.buscar_por_numero", return_value=hab),
            patch("app.reportes.service.repository.huespedes_alojados", return_value=[]),
        ):
            vacio_hab = service.registro_huespedes(db, date(2026, 12, 1), date(2026, 12, 31), "101")
            self.assertIn("101", vacio_hab.mensaje)

        # Sin filtro y sin registros -> mensaje general
        with patch("app.reportes.service.repository.huespedes_alojados", return_value=[]):
            vacio = service.registro_huespedes(db, None, None, None)
            self.assertEqual(vacio.mensaje, service.MENSAJE_SIN_HUESPEDES)

        # Con huésped alojado
        h = SimpleNamespace(id=1, nombre_completo="Carlos Loja", documento="0101010101", nacionalidad="Ecuatoriana")
        r = SimpleNamespace(
            codigo_reserva="RES-0001", fecha_entrada=date(2026, 12, 20), fecha_salida=date(2026, 12, 22),
            fecha_check_in=date(2026, 12, 20), fecha_check_out=None,
        )
        with patch("app.reportes.service.repository.huespedes_alojados", return_value=[(h, r, hab)]):
            reg = service.registro_huespedes(db, date(2026, 12, 1), date(2026, 12, 31), None)
            self.assertIsNone(reg.mensaje)
            self.assertEqual(len(reg.huespedes), 1)
            self.assertEqual(reg.huespedes[0].habitacion, "101")

    def test_rf_rep_03_reporte_ocupacion_30_de_50_y_transiciones_historicas(self) -> None:
        db = MagicMock()

        # Excede máximo de 366 días -> DatosInvalidos
        with self.assertRaises(DatosInvalidos):
            service.reporte_ocupacion(db, date(2025, 1, 1), date(2026, 1, 2), "diario")

        # Cero habitaciones disponibles -> Conflicto (excepción explícita de RF-REP-03)
        with patch("app.reportes.service.repository.historial_habitaciones_hasta", return_value=[]):
            with self.assertRaises(Conflicto):
                service.reporte_ocupacion(db, date(2026, 12, 1), date(2026, 12, 5), "diario")

        # Caso exacto SRS: 10 habitaciones habilitadas durante 5 noches (50 disponibles), 6 ocupadas todas las 5 noches (30 ocupadas) = 60.00%
        historial_10 = [
            (SimpleNamespace(habitacion_id=i, desde=date(2026, 11, 1), estado=HABILITADA), "Doble" if i <= 5 else "Suite")
            for i in range(1, 11)
        ]
        estadias_6 = [
            SimpleNamespace(
                habitacion_id=i,
                fecha_entrada=date(2026, 12, 1),
                fecha_salida=date(2026, 12, 6),
                fecha_check_in=date(2026, 12, 1),
                fecha_check_out=date(2026, 12, 6),
            )
            for i in range(1, 7)
        ]
        with (
            patch("app.reportes.service.repository.historial_habitaciones_hasta", return_value=historial_10),
            patch("app.reportes.service.repository.estadias_que_tocan", return_value=estadias_6),
        ):
            rep_diario = service.reporte_ocupacion(db, date(2026, 12, 1), date(2026, 12, 5), "diario")
            self.assertEqual(rep_diario.noches_disponibles, 50)
            self.assertEqual(rep_diario.noches_ocupadas, 30)
            self.assertEqual(rep_diario.porcentaje, Decimal("60.00"))
            self.assertEqual(len(rep_diario.detalle_diario), 5)

            rep_tipo = service.reporte_ocupacion(db, date(2026, 12, 1), date(2026, 12, 5), "tipo")
            self.assertEqual(rep_tipo.porcentaje, Decimal("60.00"))
            self.assertEqual(len(rep_tipo.detalle_por_tipo), 2)
            por_tipo = {t.tipo: t for t in rep_tipo.detalle_por_tipo}
            self.assertEqual(por_tipo["Doble"].porcentaje, Decimal("100.00"))  # 5 de 5 ocupadas
            self.assertEqual(por_tipo["Suite"].porcentaje, Decimal("20.00"))   # 1 de 5 ocupadas

        # Habitación que pasa a mantenimiento el día 3 no cuenta como disponible desde el día 3
        historial_cambio = [
            (SimpleNamespace(habitacion_id=1, desde=date(2026, 12, 1), estado=HABILITADA), "Doble"),
            (SimpleNamespace(habitacion_id=1, desde=date(2026, 12, 3), estado=MANTENIMIENTO), "Doble"),
        ]
        with patch("app.reportes.service.repository.historial_habitaciones_hasta", return_value=historial_cambio):
            cal, tipos = service.habitaciones_por_noche(db, date(2026, 12, 1), date(2026, 12, 4))
            self.assertEqual(cal[date(2026, 12, 1)], {1})
            self.assertEqual(cal[date(2026, 12, 2)], {1})
            self.assertEqual(cal[date(2026, 12, 3)], set())
            self.assertEqual(cal[date(2026, 12, 4)], set())
            self.assertEqual(tipos[1], "Doble")


class ReportesControllerUnitTest(unittest.TestCase):
    """Verifica rutas y permisos en app.reportes.controller."""

    def test_rutas_y_permisos_reportes(self) -> None:
        api = create_app(database_url=None)
        api.dependency_overrides[get_session] = lambda: MagicMock()
        admin = _usuario(1, ADMINISTRADOR)
        recep = _usuario(2, RECEPCIONISTA)
        conta = _usuario(3, CONTABILIDAD)

        with TestClient(api) as client:
            # Recepción no puede ver libro diario ni ocupación (403)
            api.dependency_overrides[usuario_actual] = lambda: recep
            self.assertEqual(client.get("/api/v1/reportes/libro-diario?fecha_inicio=2026-12-01&fecha_fin=2026-12-05").status_code, 403)
            self.assertEqual(client.get("/api/v1/reportes/ocupacion?fecha_inicio=2026-12-01&fecha_fin=2026-12-05").status_code, 403)
            with patch(
                "app.reportes.service.registro_huespedes",
                return_value=RegistroHuespedes(fecha_inicio=None, fecha_fin=None, habitacion=None, huespedes=[], mensaje="Sin datos"),
            ):
                self.assertEqual(client.get("/api/v1/reportes/huespedes").status_code, 200)

            api.dependency_overrides[usuario_actual] = lambda: conta
            with patch(
                "app.reportes.service.libro_diario",
                return_value=LibroDiario(
                    fecha_inicio=date(2026, 12, 1), fecha_fin=date(2026, 12, 5), lineas=[],
                    total_debe=Decimal("0.00"), total_haber=Decimal("0.00"), resultado_neto=Decimal("0.00"),
                ),
            ):
                self.assertEqual(client.get("/api/v1/reportes/libro-diario?fecha_inicio=2026-12-01&fecha_fin=2026-12-05").status_code, 200)

            api.dependency_overrides[usuario_actual] = lambda: admin
            with patch(
                "app.reportes.service.reporte_ocupacion",
                return_value=ReporteOcupacion(
                    fecha_inicio=date(2026, 12, 1), fecha_fin=date(2026, 12, 5), detalle="diario",
                    noches_disponibles=50, noches_ocupadas=30, porcentaje=Decimal("60.00"),
                ),
            ):
                r_oc = client.get("/api/v1/reportes/ocupacion?fecha_inicio=2026-12-01&fecha_fin=2026-12-05")
                self.assertEqual(r_oc.status_code, 200)
                self.assertEqual(r_oc.json()["porcentaje"], "60.00")


if __name__ == "__main__":
    unittest.main()
