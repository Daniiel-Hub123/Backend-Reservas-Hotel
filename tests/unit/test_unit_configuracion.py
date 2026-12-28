"""Pruebas unitarias aisladas del módulo Configuración (BE-01 y BE-02).

Requisitos cubiertos: RF-CON-01 a RF-CON-07 y RNF-01.
Diseño de referencia: SDD §§ 4.1, 4.2 y 4.4 (control de acceso en servidor, hash Argon2 y 15 min de inactividad).
"""
from __future__ import annotations

import unittest
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError

from app.configuracion import service
from app.configuracion.controller import usuario_actual
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA, CuentaContable, ParametrosHotel, Perfil, Usuario
from app.configuracion.schema import Credenciales, DatosCuenta, DatosParametros, UsuarioNuevo, validar_texto_postgres
from app.database import get_session
from app.main import create_app


def _integrity_error(constraint: str) -> IntegrityError:
    orig = SimpleNamespace(diag=SimpleNamespace(constraint_name=constraint))
    return IntegrityError("INSERT", {}, orig)


def _usuario_fake(
    uid: int = 1,
    nombre: str = "admin",
    perfil: str = ADMINISTRADOR,
    activo: bool = True,
    clave: str = "ClaveSegura2026",
) -> Usuario:
    return Usuario(
        id=uid,
        nombre_completo="Usuario Prueba",
        nombre_usuario=nombre,
        clave_hash=service.HASH_CLAVES.hash(clave),
        perfil_codigo=perfil,
        activo=activo,
    )


class ConfiguracionServiceUnitTest(unittest.TestCase):
    """Verifica la lógica de negocio de usuarios, sesiones, cuentas y parámetros."""

    def test_rf_con_01_rnf_01_iniciar_sesion_valido_y_rechazos(self) -> None:
        db = MagicMock()
        usuario = _usuario_fake(clave="AdminPass2026")
        cred_ok = Credenciales(nombre_usuario="admin", contrasena="AdminPass2026")

        with (
            patch("app.configuracion.service.repository.buscar_por_nombre", return_value=usuario),
            patch("app.configuracion.service.repository.bloquear_usuario", return_value=usuario),
        ):
            token = service.iniciar_sesion(db, cred_ok)
            self.assertTrue(len(token) >= 32)
            db.add.assert_called_once()
            sesion_guardada = db.add.call_args.args[0]
            self.assertEqual(sesion_guardada.token_hash, service.hash_token(token))
            self.assertEqual(sesion_guardada.usuario_id, usuario.id)
            db.commit.assert_called_once()

        # Contraseña errónea
        cred_mal = Credenciales(nombre_usuario="admin", contrasena="Incorrecta")
        with patch("app.configuracion.service.repository.buscar_por_nombre", return_value=usuario):
            with self.assertRaises(service.AccesoNoAutorizado):
                service.iniciar_sesion(db, cred_mal)

        # Usuario inactivo al bloquear
        usuario_inactivo = _usuario_fake(activo=False, clave="AdminPass2026")
        with (
            patch("app.configuracion.service.repository.buscar_por_nombre", return_value=usuario_inactivo),
            patch("app.configuracion.service.repository.bloquear_usuario", return_value=usuario_inactivo),
        ):
            with self.assertRaises(service.AccesoNoAutorizado):
                service.iniciar_sesion(db, cred_ok)

    def test_rnf_01_validar_sesion_vigente_expirada_e_inactiva(self) -> None:
        db = MagicMock()
        usuario = _usuario_fake()
        sesion_vigente = SimpleNamespace(
            token_hash=service.hash_token("tok-ok"),
            usuario_id=usuario.id,
            ultima_actividad=datetime.now(UTC) - timedelta(minutes=5),
        )
        with (
            patch("app.configuracion.service.repository.bloquear_sesion", return_value=sesion_vigente),
            patch("app.configuracion.service.repository.buscar_usuario", return_value=usuario),
        ):
            res = service.validar_sesion(db, "tok-ok")
            self.assertEqual(res.id, usuario.id)
            db.commit.assert_called_once()

        # Sesión inexistente
        with patch("app.configuracion.service.repository.bloquear_sesion", return_value=None):
            with self.assertRaises(service.AccesoNoAutorizado):
                service.validar_sesion(db, "tok-inexistente")

        # Sesión expirada (>= 15 min de inactividad según RNF-01)
        db.reset_mock()
        sesion_expirada = SimpleNamespace(
            token_hash=service.hash_token("tok-exp"),
            usuario_id=usuario.id,
            ultima_actividad=datetime.now(UTC) - timedelta(minutes=15, seconds=1),
        )
        with (
            patch("app.configuracion.service.repository.bloquear_sesion", return_value=sesion_expirada),
            patch("app.configuracion.service.repository.buscar_usuario", return_value=usuario),
        ):
            with self.assertRaises(service.AccesoNoAutorizado):
                service.validar_sesion(db, "tok-exp")
            db.delete.assert_called_once_with(sesion_expirada)
            db.commit.assert_called_once()

    def test_rf_con_02_registrar_usuario_y_administrador_inicial(self) -> None:
        db = MagicMock()
        db.get.return_value = Perfil(codigo=RECEPCIONISTA, nombre="Recepcionista")
        datos = UsuarioNuevo(
            nombre_completo="Ana Recepcion",
            nombre_usuario="ana.rec",
            contrasena="ClaveValida2026",
            perfil_codigo=RECEPCIONISTA,
            activo=True,
        )

        with patch("app.configuracion.service.repository.buscar_por_nombre", return_value=None):
            creado = service.registrar_usuario(db, datos)
            self.assertEqual(creado.nombre_usuario, "ana.rec")
            self.assertNotEqual(creado.clave_hash, "ClaveValida2026")
            self.assertTrue(service.HASH_CLAVES.verify("ClaveValida2026", creado.clave_hash))
            db.commit.assert_called_once()

        # Nombre duplicado previo
        with patch("app.configuracion.service.repository.buscar_por_nombre", return_value=creado):
            with self.assertRaises(service.Conflicto):
                service.registrar_usuario(db, datos)

        # Conflicto por IntegrityError concurrente
        db.commit.side_effect = _integrity_error("uq_usuario_nombre_usuario")
        with patch("app.configuracion.service.repository.buscar_por_nombre", return_value=None):
            with self.assertRaises(service.Conflicto):
                service.registrar_usuario(db, datos)
            db.rollback.assert_called()

        # Perfil inexistente
        db.get.return_value = None
        with self.assertRaises(service.RecursoInexistente):
            service.comprobar_perfil(db, "inexistente")

        # Crear administrador inicial falla si ya existe uno activo
        with (
            patch("app.configuracion.service.repository.bloquear_perfil_administrador"),
            patch("app.configuracion.service.repository.contar_administradores_activos", return_value=1),
        ):
            with self.assertRaises(service.Conflicto):
                service.crear_administrador_inicial(db, datos)

        # Crear administrador inicial exitoso cuando conteo es 0
        db.commit.side_effect = None
        db.get.return_value = Perfil(codigo=ADMINISTRADOR, nombre="Administrador")
        datos_admin = UsuarioNuevo(
            nombre_completo="Admin Principal",
            nombre_usuario="admin.inicial",
            contrasena="ClaveValida2026",
            perfil_codigo=ADMINISTRADOR,
            activo=True,
        )
        with (
            patch("app.configuracion.service.repository.bloquear_perfil_administrador"),
            patch("app.configuracion.service.repository.contar_administradores_activos", return_value=0),
            patch("app.configuracion.service.repository.buscar_por_nombre", return_value=None),
        ):
            admin = service.crear_administrador_inicial(db, datos_admin)
            self.assertEqual(admin.perfil_codigo, ADMINISTRADOR)

    def test_rf_con_03_04_cambiar_perfil_estado_y_proteger_ultimo_administrador(self) -> None:
        db = MagicMock()
        db.get.return_value = Perfil(codigo=RECEPCIONISTA, nombre="Recepcionista")
        admin = _usuario_fake(uid=1, perfil=ADMINISTRADOR, activo=True)

        # No permite degradar al último administrador activo
        with (
            patch("app.configuracion.service.repository.bloquear_perfil_administrador"),
            patch("app.configuracion.service.repository.bloquear_usuario", return_value=admin),
            patch("app.configuracion.service.repository.contar_administradores_activos", return_value=1),
        ):
            with self.assertRaises(service.Conflicto):
                service.cambiar_perfil(db, 1, RECEPCIONISTA)

        # Permite cambiar perfil si hay más de un administrador
        with (
            patch("app.configuracion.service.repository.bloquear_perfil_administrador"),
            patch("app.configuracion.service.repository.bloquear_usuario", return_value=admin),
            patch("app.configuracion.service.repository.contar_administradores_activos", return_value=2),
        ):
            actualizado = service.cambiar_perfil(db, 1, RECEPCIONISTA)
            self.assertEqual(actualizado.perfil_codigo, RECEPCIONISTA)

        # Inactivar cierra sesiones activas del usuario (RF-CON-04)
        recep = _usuario_fake(uid=2, perfil=RECEPCIONISTA, activo=True)
        with (
            patch("app.configuracion.service.repository.bloquear_perfil_administrador"),
            patch("app.configuracion.service.repository.bloquear_usuario", return_value=recep),
            patch("app.configuracion.service.repository.cerrar_sesiones_del_usuario") as cerrar,
        ):
            inactivado = service.cambiar_estado(db, 2, False)
            self.assertFalse(inactivado.activo)
            cerrar.assert_called_once_with(db, 2)

        # Usuario inexistente lanza 404
        with patch("app.configuracion.service.repository.bloquear_usuario", return_value=None):
            with self.assertRaises(service.RecursoInexistente):
                service.obtener_usuario_bloqueado(db, 999)

    def test_rf_con_05_06_cuentas_contables_y_restriccion_por_movimientos(self) -> None:
        db = MagicMock()
        datos = DatosCuenta(codigo="ing-01", nombre="Ingresos Hospedaje", clasificacion="ingreso", activo=True)
        cuenta = service.registrar_cuenta(db, datos)
        self.assertEqual(cuenta.codigo, "ING-01")
        db.commit.assert_called_once()

        # Código duplicado -> Conflicto
        db.commit.side_effect = _integrity_error("uq_cuenta_contable_codigo")
        with self.assertRaises(service.Conflicto):
            service.guardar_cuenta(db)
        db.rollback.assert_called()
        db.commit.side_effect = None

        # Cuenta con movimientos no puede cambiar código ni clasificación (RF-CON-06)
        cuenta_usada = CuentaContable(
            id=5, codigo="ING-01", nombre="Ingresos", clasificacion="ingreso", activo=True, tiene_movimientos=True
        )
        with patch("app.configuracion.service.repository.bloquear_cuenta", return_value=cuenta_usada):
            datos_cambio_codigo = DatosCuenta(codigo="ING-99", nombre="Ingresos", clasificacion="ingreso", activo=True)
            with self.assertRaises(service.Conflicto):
                service.actualizar_cuenta(db, 5, datos_cambio_codigo)

            # Sí permite actualizar nombre o desactivar conservando código y clasificación
            datos_inactivar = DatosCuenta(codigo="ING-01", nombre="Ingresos Históricos", clasificacion="ingreso", activo=False)
            res = service.actualizar_cuenta(db, 5, datos_inactivar)
            self.assertFalse(res.activo)
            self.assertEqual(res.nombre, "Ingresos Históricos")

        with patch("app.configuracion.service.repository.bloquear_cuenta", return_value=None):
            with self.assertRaises(service.RecursoInexistente):
                service.obtener_cuenta_bloqueada(db, 777)

    def test_rf_con_07_parametros_hotel_y_operaciones_monetarias(self) -> None:
        db = MagicMock()
        params = ParametrosHotel(
            id=1,
            nombre_comercial="Hotel Cuenca",
            direccion="Av. Principal",
            telefono="072000000",
            moneda="USD",
            zona_horaria="America/Guayaquil",
            hora_entrada="14:00",
            hora_salida="11:00",
            impuesto=Decimal("15.00"),
            cuenta_hospedaje_id=1,
            tiene_operaciones_monetarias=True,
        )
        datos_eur = DatosParametros(
            nombre_comercial="Hotel Cuenca",
            direccion="Av. Principal",
            telefono="072000000",
            moneda="EUR",
            zona_horaria="America/Guayaquil",
            hora_entrada="14:00",
            hora_salida="11:00",
            impuesto=Decimal("15.00"),
            cuenta_hospedaje_id=1,
        )

        # Rechaza cambio de moneda cuando existen operaciones monetarias
        with patch("app.configuracion.service.repository.obtener_parametros", return_value=params):
            with self.assertRaises(service.Conflicto):
                service.actualizar_parametros(db, datos_eur)

        # Actualización válida conservando moneda
        params.tiene_operaciones_monetarias = False
        cuenta_ing = CuentaContable(id=1, codigo="ING-01", nombre="Hospedaje", clasificacion="ingreso", activo=True)
        db.get.return_value = SimpleNamespace(codigo="EUR")
        with (
            patch("app.configuracion.service.repository.obtener_parametros", return_value=params),
            patch("app.configuracion.service.repository.bloquear_cuenta", return_value=cuenta_ing),
        ):
            actualizado = service.actualizar_parametros(db, datos_eur)
            self.assertEqual(actualizado.moneda, "EUR")
            db.commit.assert_called()

        # Cuenta inactiva o clasificación incorrecta es rechazada
        cuenta_gasto = CuentaContable(id=2, codigo="GAS-01", nombre="Limpieza", clasificacion="gasto", activo=True)
        with self.assertRaises(service.Conflicto):
            service.validar_cuenta_activa(cuenta_gasto, "ingreso")

        # preparar_operacion_monetaria y preparar_cuenta_para_movimiento marcan banderas sin commit
        db.reset_mock()
        with (
            patch("app.configuracion.service.repository.obtener_parametros", return_value=params),
            patch("app.configuracion.service.repository.bloquear_cuenta", return_value=cuenta_ing),
        ):
            p_res = service.preparar_operacion_monetaria(db)
            self.assertTrue(p_res.tiene_operaciones_monetarias)
            c_res = service.preparar_cuenta_para_movimiento(db, "ingreso")
            self.assertTrue(c_res.tiene_movimientos)
            db.commit.assert_not_called()

        # Parámetros incompletos -> RecursoInexistente
        with patch("app.configuracion.service.repository.obtener_parametros", return_value=None):
            with self.assertRaises(service.RecursoInexistente):
                service.consultar_parametros(db)

    def test_validadores_esquema_configuracion(self) -> None:
        self.assertEqual(validar_texto_postgres("Texto limpio"), "Texto limpio")
        with self.assertRaises(ValueError):
            validar_texto_postgres("Texto\x00invalido")

        with self.assertRaises(ValidationError):
            DatosParametros(
                nombre_comercial="Hotel",
                direccion="Dir",
                telefono="070000000",
                moneda="USD",
                zona_horaria="Zona/Inexistente",
                hora_entrada="14:00",
                hora_salida="11:00",
                impuesto=Decimal("15.00"),
                cuenta_hospedaje_id=1,
            )


class ConfiguracionControllerUnitTest(unittest.TestCase):
    """Pruebas unitarias de controladores y permisos en app.configuracion.controller."""

    def setUp(self) -> None:
        self.api = create_app(database_url=None)
        self.db_mock = MagicMock()
        self.api.dependency_overrides[get_session] = lambda: self.db_mock

    def test_autorizacion_y_rutas_de_configuracion(self) -> None:
        admin = _usuario_fake(uid=1, perfil=ADMINISTRADOR)
        recep = _usuario_fake(uid=2, nombre="recep", perfil=RECEPCIONISTA)
        conta = _usuario_fake(uid=3, nombre="conta", perfil=CONTABILIDAD)

        with TestClient(self.api) as client:
            # Sin token -> 401
            self.assertEqual(client.get("/api/v1/auth/me").status_code, 401)

            # Con token válido en cabecera -> llama validar_sesion
            with patch("app.configuracion.service.validar_sesion", return_value=admin):
                me = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer token-demo"})
                self.assertEqual(me.status_code, 200)
                self.assertEqual(me.json()["perfil_codigo"], ADMINISTRADOR)

            # Login delega al servicio
            with patch("app.configuracion.service.iniciar_sesion", return_value="jwt-simulado"):
                r_login = client.post("/api/v1/auth/login", json={"nombre_usuario": "admin", "contrasena": "abc"})
                self.assertEqual(r_login.status_code, 200)
                self.assertEqual(r_login.json()["token"], "jwt-simulado")

            # Recepcionista bloqueado en rutas de administrador (403)
            self.api.dependency_overrides[usuario_actual] = lambda: recep
            self.assertEqual(client.get("/api/v1/perfiles").status_code, 403)

            # Contabilidad puede consultar cuentas contables, pero no crearlas
            self.api.dependency_overrides[usuario_actual] = lambda: conta
            cuenta = CuentaContable(
                id=1, codigo="ING-01", nombre="Hospedaje", clasificacion="ingreso", activo=True, tiene_movimientos=False
            )
            with patch("app.configuracion.repository.listar_cuentas", return_value=[cuenta]):
                r_cuentas = client.get("/api/v1/cuentas-contables")
                self.assertEqual(r_cuentas.status_code, 200)
                self.assertEqual(r_cuentas.json()[0]["codigo"], "ING-01")
            self.assertEqual(
                client.post(
                    "/api/v1/cuentas-contables",
                    json={"codigo": "GAS-01", "nombre": "Agua", "clasificacion": "gasto", "activo": True},
                ).status_code,
                403,
            )

            # Administrador ejecuta todos los endpoints del controlador
            self.api.dependency_overrides[usuario_actual] = lambda: admin
            with patch("app.configuracion.repository.listar_perfiles", return_value=[Perfil(codigo="administrador", nombre="Admin")]):
                self.assertEqual(client.get("/api/v1/perfiles").status_code, 200)
            with patch("app.configuracion.service.registrar_usuario", return_value=recep):
                r_u = client.post(
                    "/api/v1/usuarios",
                    json={
                        "nombre_completo": "Recep",
                        "nombre_usuario": "recep",
                        "contrasena": "Password123",
                        "perfil_codigo": "recepcionista",
                        "activo": True,
                    },
                )
                self.assertEqual(r_u.status_code, 201)
            with patch("app.configuracion.service.cambiar_perfil", return_value=recep):
                self.assertEqual(client.patch("/api/v1/usuarios/2/perfil", json={"perfil_codigo": "contabilidad"}).status_code, 200)
            with patch("app.configuracion.service.cambiar_estado", return_value=recep):
                self.assertEqual(client.patch("/api/v1/usuarios/2/estado", json={"activo": False}).status_code, 200)
            with patch("app.configuracion.service.registrar_cuenta", return_value=cuenta):
                self.assertEqual(
                    client.post(
                        "/api/v1/cuentas-contables",
                        json={"codigo": "ING-01", "nombre": "Hospedaje", "clasificacion": "ingreso", "activo": True},
                    ).status_code,
                    201,
                )
            with patch("app.configuracion.service.actualizar_cuenta", return_value=cuenta):
                self.assertEqual(
                    client.put(
                        "/api/v1/cuentas-contables/1",
                        json={"codigo": "ING-01", "nombre": "Hospedaje", "clasificacion": "ingreso", "activo": True},
                    ).status_code,
                    200,
                )
            params = ParametrosHotel(
                id=1,
                nombre_comercial="Hotel",
                direccion="Dir",
                telefono="0700",
                moneda="USD",
                zona_horaria="America/Guayaquil",
                hora_entrada="14:00",
                hora_salida="11:00",
                impuesto=Decimal("15.00"),
                cuenta_hospedaje_id=1,
                tiene_operaciones_monetarias=False,
            )
            with patch("app.configuracion.service.consultar_parametros", return_value=params):
                self.assertEqual(client.get("/api/v1/parametros-hotel").status_code, 200)
            with patch("app.configuracion.service.actualizar_parametros", return_value=params):
                self.assertEqual(
                    client.put(
                        "/api/v1/parametros-hotel",
                        json={
                            "nombre_comercial": "Hotel",
                            "direccion": "Dir",
                            "telefono": "0700",
                            "moneda": "USD",
                            "zona_horaria": "America/Guayaquil",
                            "hora_entrada": "14:00",
                            "hora_salida": "11:00",
                            "impuesto": "15.00",
                            "cuenta_hospedaje_id": 1,
                        },
                    ).status_code,
                    200,
                )


if __name__ == "__main__":
    unittest.main()
