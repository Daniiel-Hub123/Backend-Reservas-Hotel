"""Pruebas unitarias aisladas de Habitaciones y Disponibilidad (BE-03).

Requisitos cubiertos: RF-RES-01 y RF-RES-02.
Diseño de referencia: SDD Fig. 1 (Diagrama de clases), Fig. 2 (ER) y § 4.4.
"""
from __future__ import annotations

import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.configuracion.controller import usuario_actual
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, Usuario
from app.configuracion.service import Conflicto, RecursoInexistente
from app.database import get_session
from app.habitaciones import repository, service
from app.habitaciones.model import (
    FUERA_DE_SERVICIO,
    HABILITADA,
    MANTENIMIENTO,
    EstadoHabitacionHistorico,
    Habitacion,
)
from app.habitaciones.schema import CambioEstadoHabitacion, DatosHabitacion, DisponibilidadRespuesta
from app.habitaciones.service import DatosInvalidos
from app.main import create_app


def _usuario(uid: int = 1, perfil: str = ADMINISTRADOR) -> Usuario:
    return Usuario(
        id=uid,
        nombre_completo="Personal Hotel",
        nombre_usuario="personal",
        clave_hash="hash",
        perfil_codigo=perfil,
        activo=True,
    )


def _habitacion(
    hid: int = 1,
    numero: str = "204",
    tipo: str = "Doble",
    capacidad: int = 2,
    tarifa: str = "65.00",
    estado: str = HABILITADA,
) -> Habitacion:
    return Habitacion(
        id=hid,
        numero=numero,
        tipo=tipo,
        capacidad_maxima=capacidad,
        tarifa_noche=Decimal(tarifa),
        estado_operativo=estado,
    )


class HabitacionesModelYSchemaUnitTest(unittest.TestCase):
    """Pruebas unitarias del modelo de dominio y esquemas de validación de habitaciones."""

    def test_rf_res_02_es_reservable_segun_estado_operativo(self) -> None:
        self.assertTrue(_habitacion(estado=HABILITADA).es_reservable())
        self.assertFalse(_habitacion(estado=MANTENIMIENTO).es_reservable())
        self.assertFalse(_habitacion(estado=FUERA_DE_SERVICIO).es_reservable())

    def test_rf_res_02_esquemas_normalizan_y_rechazan_entradas_invalidas(self) -> None:
        datos = DatosHabitacion(
            numero="  204a ",
            tipo="  Doble  ",
            capacidad_maxima=2,
            tarifa_noche=Decimal("65.00"),
        )
        self.assertEqual(datos.numero, "204A")
        self.assertEqual(datos.tipo, "Doble")
        self.assertEqual(datos.estado_operativo, HABILITADA)

        cambio = CambioEstadoHabitacion(estado_operativo=MANTENIMIENTO)
        self.assertEqual(cambio.estado_operativo, MANTENIMIENTO)

        for kwargs in (
            {"numero": "   ", "tipo": "Doble", "capacidad_maxima": 2, "tarifa_noche": Decimal("65.00")},
            {"numero": "204\x00", "tipo": "Doble", "capacidad_maxima": 2, "tarifa_noche": Decimal("65.00")},
            {"numero": "204", "tipo": "   ", "capacidad_maxima": 2, "tarifa_noche": Decimal("65.00")},
            {"numero": "204", "tipo": "Doble", "capacidad_maxima": 0, "tarifa_noche": Decimal("65.00")},
            {"numero": "204", "tipo": "Doble", "capacidad_maxima": 2, "tarifa_noche": Decimal("0.00")},
            {"numero": "204", "tipo": "Doble", "capacidad_maxima": 2, "tarifa_noche": Decimal("65.125")},
            {
                "numero": "204",
                "tipo": "Doble",
                "capacidad_maxima": 2,
                "tarifa_noche": Decimal("65.00"),
                "estado_operativo": "ocupada",
            },
        ):
            with self.assertRaises(ValidationError):
                DatosHabitacion(**kwargs)


class HabitacionesRepositoryUnitTest(unittest.TestCase):
    """Pruebas unitarias aisladas de las consultas de app.habitaciones.repository."""

    def test_consultas_basicas_y_bloqueo_de_habitaciones(self) -> None:
        db = MagicMock()
        hab = _habitacion()

        db.scalars.return_value = [hab]
        self.assertEqual(repository.listar_habitaciones(db), [hab])

        self.assertEqual(repository.numeros_por_habitacion(db, []), {})
        db.execute.assert_not_called()

        db.execute.return_value = [(1, "101"), (2, "204")]
        self.assertEqual(repository.numeros_por_habitacion(db, [1, 2]), {1: "101", 2: "204"})

        db.get.return_value = hab
        self.assertEqual(repository.buscar_habitacion(db, 1), hab)
        self.assertEqual(repository.bloquear_habitacion(db, 1), hab)
        db.get.assert_called_with(Habitacion, 1, populate_existing=True, with_for_update=True)

        db.scalar.return_value = hab
        self.assertEqual(repository.buscar_por_numero(db, "204"), hab)

    def test_listar_habitaciones_habilitadas_aplica_filtros_opcionales(self) -> None:
        db = MagicMock()
        hab = _habitacion()
        db.scalars.return_value = [hab]

        self.assertEqual(repository.listar_habitaciones_habilitadas(db), [hab])
        self.assertEqual(repository.listar_habitaciones_habilitadas(db, tipo="   "), [hab])
        resultado = repository.listar_habitaciones_habilitadas(
            db,
            tipo=" doble ",
            capacidad_minima=2,
            excluir_ids={99},
        )
        self.assertEqual(resultado, [hab])
        self.assertEqual(db.scalars.call_count, 3)


class HabitacionesServiceUnitTest(unittest.TestCase):
    """Pruebas aisladas de reglas de negocio de RF-RES-01 y RF-RES-02."""

    def test_fecha_actual_hotel_y_regla_de_solapamiento(self) -> None:
        self.assertIsInstance(service.fecha_actual_en_zona("America/Guayaquil"), date)

        db = MagicMock()
        with (
            patch(
                "app.habitaciones.service.configuracion_repository.obtener_parametros",
                return_value=SimpleNamespace(zona_horaria="America/Guayaquil"),
            ),
            patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date(2026, 12, 10)),
        ):
            self.assertEqual(service.fecha_actual_hotel(db), date(2026, 12, 10))

        with patch("app.habitaciones.service.configuracion_repository.obtener_parametros", return_value=None):
            self.assertIsInstance(service.fecha_actual_hotel(db), date)

        # Criterio de aceptación RF-RES-01: 10–12 deja libre 12–14 y 08–10, pero solapa con 11–13
        e_res, s_res = date(2026, 12, 10), date(2026, 12, 12)
        self.assertFalse(service.hay_solapamiento_fechas(e_res, s_res, date(2026, 12, 12), date(2026, 12, 14)))
        self.assertFalse(service.hay_solapamiento_fechas(e_res, s_res, date(2026, 12, 8), date(2026, 12, 10)))
        self.assertTrue(service.hay_solapamiento_fechas(e_res, s_res, date(2026, 12, 11), date(2026, 12, 13)))
        self.assertTrue(service.hay_solapamiento_fechas(e_res, s_res, date(2026, 12, 9), date(2026, 12, 13)))

        with patch(
            "app.habitaciones.service.reservas_repository.listar_codigos_reservas_vigentes_desde",
            return_value=["RES-0001"],
        ):
            self.assertEqual(
                service.consultar_reservas_vigentes_en_conflicto(db, 1, date(2026, 12, 10)),
                ["RES-0001"],
            )

        with patch(
            "app.habitaciones.service.reservas_repository.listar_habitaciones_ocupadas_en_rango",
            return_value={2},
        ):
            self.assertEqual(
                service.consultar_habitaciones_ocupadas_en_rango(db, date(2026, 12, 10), date(2026, 12, 12)),
                {2},
            )

    def test_rf_res_02_listar_consultar_y_registrar_habitacion(self) -> None:
        db = MagicMock()
        hab = _habitacion()

        with patch("app.habitaciones.service.repository.listar_habitaciones", return_value=[hab]):
            self.assertEqual(service.listar_habitaciones(db), [hab])

        with patch("app.habitaciones.service.repository.buscar_habitacion", return_value=hab):
            self.assertEqual(service.consultar_habitacion(db, 1), hab)

        with patch("app.habitaciones.service.repository.buscar_habitacion", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.consultar_habitacion(db, 99)

        datos = DatosHabitacion(numero="204", tipo="Doble", capacidad_maxima=2, tarifa_noche=Decimal("65.00"))

        # Rechazo por número duplicado detectado previamente
        with patch("app.habitaciones.service.repository.buscar_por_numero", return_value=hab):
            with self.assertRaises(Conflicto):
                service.registrar_habitacion(db, datos)

        # Alta exitosa: persiste Habitacion y EstadoHabitacionHistorico en la misma transacción
        def asignar_id() -> None:
            for llamada in db.add.call_args_list:
                entidad = llamada.args[0]
                if isinstance(entidad, Habitacion):
                    entidad.id = 7

        db.flush.side_effect = asignar_id
        with (
            patch("app.habitaciones.service.repository.buscar_por_numero", return_value=None),
            patch("app.habitaciones.service.fecha_actual_hotel", return_value=date(2026, 12, 10)),
        ):
            creada = service.registrar_habitacion(db, datos)
            self.assertEqual(creada.numero, "204")
            self.assertEqual(creada.id, 7)
            self.assertEqual(db.add.call_count, 2)
            self.assertIsInstance(db.add.call_args_list[1].args[0], EstadoHabitacionHistorico)
            db.commit.assert_called_once()

        # Colisión concurrente uq_habitacion_numero -> rollback y Conflicto
        db.reset_mock()
        db.flush.side_effect = None
        orig = SimpleNamespace(diag=SimpleNamespace(constraint_name="uq_habitacion_numero"))
        db.commit.side_effect = IntegrityError("INSERT", {}, orig)
        with (
            patch("app.habitaciones.service.repository.buscar_por_numero", return_value=None),
            patch("app.habitaciones.service.fecha_actual_hotel", return_value=date(2026, 12, 10)),
        ):
            with self.assertRaises(Conflicto):
                service.registrar_habitacion(db, datos)
            db.rollback.assert_called_once()

        # Otro IntegrityError desconocido se re-lanza tras rollback
        db.reset_mock()
        orig_otro = SimpleNamespace(diag=SimpleNamespace(constraint_name="otra_constraint"))
        db.commit.side_effect = IntegrityError("INSERT", {}, orig_otro)
        with (
            patch("app.habitaciones.service.repository.buscar_por_numero", return_value=None),
            patch("app.habitaciones.service.fecha_actual_hotel", return_value=date(2026, 12, 10)),
        ):
            with self.assertRaises(IntegrityError):
                service.registrar_habitacion(db, datos)
            db.rollback.assert_called_once()

    def test_rf_res_02_cambiar_estado_habitacion_y_bloqueo_por_conflictos(self) -> None:
        db = MagicMock()

        with patch("app.habitaciones.service.repository.bloquear_habitacion", return_value=None):
            with self.assertRaises(RecursoInexistente):
                service.cambiar_estado_habitacion(db, 99, MANTENIMIENTO)

        # Sin cambio real de estado -> retorna inmediatamente sin commit
        hab_igual = _habitacion(estado=HABILITADA)
        with patch("app.habitaciones.service.repository.bloquear_habitacion", return_value=hab_igual):
            resultado = service.cambiar_estado_habitacion(db, 1, HABILITADA)
            self.assertIs(resultado, hab_igual)
            db.commit.assert_not_called()

        # Cambio a mantenimiento bloqueado por reservas vigentes en conflicto
        hab_con_reserva = _habitacion(estado=HABILITADA)
        with (
            patch("app.habitaciones.service.repository.bloquear_habitacion", return_value=hab_con_reserva),
            patch("app.habitaciones.service.fecha_actual_hotel", return_value=date(2026, 12, 10)),
            patch("app.habitaciones.service.consultar_reservas_vigentes_en_conflicto", return_value=["RES-0001", "RES-0002"]),
        ):
            with self.assertRaises(Conflicto) as ctx:
                service.cambiar_estado_habitacion(db, 1, MANTENIMIENTO)
            self.assertIn("RES-0001", str(ctx.exception))
            self.assertIn("RES-0002", str(ctx.exception))
            self.assertEqual(hab_con_reserva.estado_operativo, HABILITADA)

        # Cambio válido a mantenimiento sin conflictos -> guarda historial y commit
        hab_libre = _habitacion(estado=HABILITADA)
        with (
            patch("app.habitaciones.service.repository.bloquear_habitacion", return_value=hab_libre),
            patch("app.habitaciones.service.fecha_actual_hotel", return_value=date(2026, 12, 10)),
            patch("app.habitaciones.service.consultar_reservas_vigentes_en_conflicto", return_value=[]),
        ):
            actualizada = service.cambiar_estado_habitacion(db, 1, MANTENIMIENTO)
            self.assertEqual(actualizada.estado_operativo, MANTENIMIENTO)
            db.add.assert_called_once()
            db.commit.assert_called_once()

        # Rehabilitación a habilitada no necesita consultar conflictos
        db.reset_mock()
        hab_mant = _habitacion(estado=MANTENIMIENTO)
        with (
            patch("app.habitaciones.service.repository.bloquear_habitacion", return_value=hab_mant),
            patch("app.habitaciones.service.fecha_actual_hotel", return_value=date(2026, 12, 10)),
            patch("app.habitaciones.service.consultar_reservas_vigentes_en_conflicto") as mock_conf,
        ):
            rehabilitada = service.cambiar_estado_habitacion(db, 1, HABILITADA)
            self.assertEqual(rehabilitada.estado_operativo, HABILITADA)
            mock_conf.assert_not_called()
            db.commit.assert_called_once()

    def test_rf_res_01_consultar_disponibilidad_validaciones_y_resultados(self) -> None:
        db = MagicMock()
        params = SimpleNamespace(zona_horaria="America/Guayaquil", hora_entrada="14:00", hora_salida="11:00")
        hab = _habitacion()

        with (
            patch("app.habitaciones.service.configuracion_service.consultar_parametros", return_value=params),
            patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date(2026, 12, 10)),
        ):
            with self.assertRaises(DatosInvalidos):
                service.consultar_disponibilidad(db, date(2026, 12, 9), date(2026, 12, 11))
            with self.assertRaises(DatosInvalidos):
                service.consultar_disponibilidad(db, date(2026, 12, 10), date(2026, 12, 10))
            with self.assertRaises(DatosInvalidos):
                service.consultar_disponibilidad(db, date(2026, 12, 10), date(2026, 12, 12), tipo="Doble\x00")

            with (
                patch("app.habitaciones.service.consultar_habitaciones_ocupadas_en_rango", return_value={99}),
                patch("app.habitaciones.service.repository.listar_habitaciones_habilitadas", return_value=[hab]),
            ):
                resp = service.consultar_disponibilidad(
                    db, date(2026, 12, 12), date(2026, 12, 14), tipo="Doble", capacidad_minima=2
                )
                self.assertEqual(resp.noches, 2)
                self.assertEqual(resp.hora_entrada, "14:00")
                self.assertEqual(resp.hora_salida, "11:00")
                self.assertIsNone(resp.mensaje)
                self.assertEqual(len(resp.habitaciones), 1)

            with (
                patch("app.habitaciones.service.consultar_habitaciones_ocupadas_en_rango", return_value={1}),
                patch("app.habitaciones.service.repository.listar_habitaciones_habilitadas", return_value=[]),
            ):
                vacia = service.consultar_disponibilidad(db, date(2026, 12, 11), date(2026, 12, 13))
                self.assertEqual(vacia.habitaciones, [])
                self.assertEqual(vacia.mensaje, service.MENSAJE_SIN_DISPONIBILIDAD)


class HabitacionesControllerUnitTest(unittest.TestCase):
    """Verifica rutas, respuestas y control de perfiles de app.habitaciones.controller."""

    def test_rutas_y_permisos_de_habitaciones(self) -> None:
        api = create_app(database_url=None)
        api.dependency_overrides[get_session] = lambda: MagicMock()
        admin = _usuario(1, ADMINISTRADOR)
        recep = _usuario(2, RECEPCIONISTA)
        conta = _usuario(3, CONTABILIDAD)
        hab = _habitacion()
        disp = DisponibilidadRespuesta(
            fecha_entrada=date(2026, 12, 12),
            fecha_salida=date(2026, 12, 14),
            noches=2,
            hora_entrada="14:00",
            hora_salida="11:00",
            mensaje=None,
            habitaciones=[hab],
        )

        with TestClient(api) as client:
            # Consulta permitida a recepcionista y contabilidad; alta y cambio de estado -> 403
            api.dependency_overrides[usuario_actual] = lambda: recep
            with patch("app.habitaciones.service.listar_habitaciones", return_value=[hab]):
                self.assertEqual(client.get("/api/v1/habitaciones").status_code, 200)
            with patch("app.habitaciones.service.consultar_habitacion", return_value=hab):
                self.assertEqual(client.get("/api/v1/habitaciones/1").status_code, 200)
            with patch("app.habitaciones.service.consultar_disponibilidad", return_value=disp):
                res_disp = client.get(
                    "/api/v1/habitaciones/disponibilidad",
                    params={"fecha_entrada": "2026-12-12", "fecha_salida": "2026-12-14"},
                )
                self.assertEqual(res_disp.status_code, 200)
                self.assertEqual(res_disp.json()["noches"], 2)

            self.assertEqual(
                client.post(
                    "/api/v1/habitaciones",
                    json={"numero": "204", "tipo": "Doble", "capacidad_maxima": 2, "tarifa_noche": "65.00"},
                ).status_code,
                403,
            )
            self.assertEqual(
                client.patch("/api/v1/habitaciones/1/estado", json={"estado_operativo": "mantenimiento"}).status_code,
                403,
            )

            api.dependency_overrides[usuario_actual] = lambda: conta
            with patch("app.habitaciones.service.consultar_disponibilidad", return_value=disp):
                self.assertEqual(
                    client.get(
                        "/api/v1/habitaciones/disponibilidad",
                        params={"fecha_entrada": "2026-12-12", "fecha_salida": "2026-12-14"},
                    ).status_code,
                    200,
                )

            # Administrador puede registrar y actualizar estado operativo
            api.dependency_overrides[usuario_actual] = lambda: admin
            with patch("app.habitaciones.service.registrar_habitacion", return_value=hab):
                creada = client.post(
                    "/api/v1/habitaciones",
                    json={"numero": "204", "tipo": "Doble", "capacidad_maxima": 2, "tarifa_noche": "65.00"},
                )
                self.assertEqual(creada.status_code, 201)
                self.assertEqual(creada.json()["numero"], "204")

            hab_mant = _habitacion(estado=MANTENIMIENTO)
            with patch("app.habitaciones.service.cambiar_estado_habitacion", return_value=hab_mant):
                actualizada = client.patch(
                    "/api/v1/habitaciones/1/estado",
                    json={"estado_operativo": "mantenimiento"},
                )
                self.assertEqual(actualizada.status_code, 200)
                self.assertEqual(actualizada.json()["estado_operativo"], "mantenimiento")

            # Validación 422 en español y mapeo de excepciones de dominio (404 / 409)
            invalida = client.post(
                "/api/v1/habitaciones",
                json={"numero": "204", "tipo": "Doble", "capacidad_maxima": 0, "tarifa_noche": "65.00"},
            )
            self.assertEqual(invalida.status_code, 422)
            self.assertIn("mayor que 0", invalida.json()["detail"][0]["msg"])

            with patch("app.habitaciones.service.consultar_habitacion", side_effect=RecursoInexistente("No existe")):
                self.assertEqual(client.get("/api/v1/habitaciones/999").status_code, 404)

            with patch("app.habitaciones.service.cambiar_estado_habitacion", side_effect=Conflicto("Conflicto")):
                self.assertEqual(
                    client.patch("/api/v1/habitaciones/1/estado", json={"estado_operativo": "mantenimiento"}).status_code,
                    409,
                )


if __name__ == "__main__":
    unittest.main()
