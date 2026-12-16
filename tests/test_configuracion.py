import asyncio
from datetime import UTC, datetime, timedelta
import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.configuracion.model import ADMINISTRADOR, Sesion, Usuario
from app.configuracion.schema import UsuarioNuevo
from app.configuracion.service import (
    Conflicto, crear_administrador_inicial, hash_token, preparar_cuenta_para_movimiento,
    preparar_operacion_monetaria,
)
from app.database import create_database_engine
from app.main import create_app

API = "/api/v1"
CLAVE = "clave-de-pruebas"


@unittest.skipUnless(os.getenv("HOTEL_TEST_DATABASE_URL"), "Define HOTEL_TEST_DATABASE_URL para probar PostgreSQL.")
class ConfiguracionTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        url = make_url(os.environ["HOTEL_TEST_DATABASE_URL"])
        schema = f"test_hotel_{uuid4().hex}"
        engine = create_database_engine(url.render_as_string(hide_password=False))
        self.addCleanup(engine.dispose)
        with engine.begin() as connection:
            connection.execute(CreateSchema(schema))

        def borrar_esquema() -> None:
            with engine.begin() as connection:
                connection.execute(DropSchema(schema, cascade=True))

        self.addCleanup(borrar_esquema)
        url = url.update_query_dict({"options": f"-csearch_path={schema}"})
        self.url = url.render_as_string(hide_password=False)
        with patch.dict(os.environ, DATABASE_URL=self.url):
            command.upgrade(Config("alembic.ini"), "head")
        self.engine = create_database_engine(self.url)
        self.addCleanup(self.engine.dispose)
        with Session(self.engine) as db:
            datos = UsuarioNuevo(
                nombre_completo="Administrador de pruebas", nombre_usuario="admin",
                contrasena=CLAVE, perfil_codigo=ADMINISTRADOR, activo=True,
            )
            self.admin_id = crear_administrador_inicial(db, datos).id

    async def asyncSetUp(self) -> None:
        api = create_app(self.url)
        await self.enterAsyncContext(api.router.lifespan_context(api))
        self.client = await self.enterAsyncContext(AsyncClient(transport=ASGITransport(app=api), base_url="http://test"))
        self.admin = await self.login("admin")

    async def login(self, usuario: str) -> dict[str, str]:
        respuesta = await self.client.post(f"{API}/auth/login", json={
            "nombre_usuario": usuario, "contrasena": CLAVE,
        })
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        return {"Authorization": f"Bearer {respuesta.json()['token']}"}

    def datos_usuario(self, usuario: str, perfil: str = "recepcionista", activo: bool = True) -> dict:
        return {
            "nombre_completo": "Cuenta de prueba", "nombre_usuario": usuario,
            "contrasena": CLAVE, "perfil_codigo": perfil, "activo": activo,
        }

    async def test_registro_protegido_y_nombre_unico(self) -> None:
        datos = self.datos_usuario("  Recepcion  ")
        self.assertEqual((await self.client.post(f"{API}/usuarios", json=datos)).status_code, 401)
        invalido = {**datos, "perfil_codigo": "inexistente"}
        self.assertEqual((await self.client.post(f"{API}/usuarios", json=invalido, headers=self.admin)).status_code, 404)
        respuesta = await self.client.post(f"{API}/usuarios", json=datos, headers=self.admin)
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        self.assertEqual(respuesta.json()["nombre_usuario"], "recepcion")
        self.assertNotIn("clave_hash", respuesta.json())
        self.assertEqual((await self.client.post(f"{API}/usuarios", json=datos, headers=self.admin)).status_code, 409)
        clave_corta = {**datos, "contrasena": "secreto"}
        invalida = await self.client.post(f"{API}/usuarios", json=clave_corta, headers=self.admin)
        self.assertEqual(invalida.status_code, 422)
        self.assertNotIn("secreto", invalida.text)
        self.assertIn("al menos 8 caracteres", invalida.json()["detail"][0]["msg"])
        with Session(self.engine) as db:
            cuenta = db.scalars(select(Usuario).where(Usuario.nombre_usuario == "recepcion")).one()
            self.assertTrue(cuenta.clave_hash.startswith("$argon2"))

    async def test_cambio_de_perfil_e_inactivacion(self) -> None:
        creada = await self.client.post(f"{API}/usuarios", json=self.datos_usuario("personal"), headers=self.admin)
        usuario_id = creada.json()["id"]
        personal = await self.login("personal")
        self.assertEqual((await self.client.get(f"{API}/perfiles", headers=personal)).status_code, 403)
        cambio = await self.client.patch(
            f"{API}/usuarios/{usuario_id}/perfil", json={"perfil_codigo": "contabilidad"}, headers=self.admin
        )
        self.assertEqual(cambio.status_code, 200)
        perfil_actual = await self.client.get(f"{API}/auth/me", headers=personal)
        self.assertEqual(perfil_actual.json()["perfil_codigo"], "contabilidad")
        for activo in (False, True):
            cambio = await self.client.patch(
                f"{API}/usuarios/{usuario_id}/estado", json={"activo": activo}, headers=self.admin
            )
            self.assertEqual(cambio.status_code, 200)
            self.assertEqual((await self.client.get(f"{API}/auth/me", headers=personal)).status_code, 401)
            if not activo:
                entrada = await self.client.post(f"{API}/auth/login", json={
                    "nombre_usuario": "personal", "contrasena": CLAVE,
                })
                self.assertEqual(entrada.status_code, 401)
        await self.login("personal")

    async def test_inactividad_y_ultimo_administrador(self) -> None:
        perfil = await self.client.patch(
            f"{API}/usuarios/{self.admin_id}/perfil", json={"perfil_codigo": "recepcionista"}, headers=self.admin
        )
        self.assertEqual(perfil.status_code, 409)
        estado = await self.client.patch(
            f"{API}/usuarios/{self.admin_id}/estado", json={"activo": False}, headers=self.admin
        )
        self.assertEqual(estado.status_code, 409)
        token = self.admin["Authorization"].split()[1]
        with Session(self.engine) as db:
            sesion = db.get(Sesion, hash_token(token))
            sesion.ultima_actividad = datetime.now(UTC) - timedelta(minutes=16)
            db.commit()
        self.assertEqual((await self.client.get(f"{API}/auth/me", headers=self.admin)).status_code, 401)
        acceso = await self.client.post(f"{API}/auth/login", json={
            "nombre_usuario": "admin", "contrasena": "incorrecta",
        })
        self.assertEqual(acceso.status_code, 401)
        self.assertEqual(acceso.json()["detail"], "Acceso no autorizado.")

    async def test_desactivaciones_simultaneas_conservan_un_administrador(self) -> None:
        creada = await self.client.post(
            f"{API}/usuarios", json=self.datos_usuario("segundo", ADMINISTRADOR), headers=self.admin
        )
        self.assertEqual(creada.status_code, 201, creada.text)
        segundo = await self.login("segundo")
        respuestas = await asyncio.gather(
            self.client.patch(f"{API}/usuarios/{self.admin_id}/estado", json={"activo": False}, headers=self.admin),
            self.client.patch(f"{API}/usuarios/{creada.json()['id']}/estado", json={"activo": False}, headers=segundo),
        )
        self.assertEqual(sorted(r.status_code for r in respuestas), [200, 409])

    def datos_cuenta(self, codigo: str = "ING-01", clasificacion: str = "ingreso", activo: bool = True) -> dict:
        return {"codigo": codigo, "nombre": "Cuenta de prueba", "clasificacion": clasificacion, "activo": activo}

    async def crear_cuenta(self, **opciones) -> int:
        datos = self.datos_cuenta(**opciones)
        respuesta = await self.client.post(f"{API}/cuentas-contables", json=datos, headers=self.admin)
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        return respuesta.json()["id"]

    def datos_parametros(self, cuenta_id: int) -> dict:
        return {
            "nombre_comercial": "Hotel de prueba", "direccion": "Dirección de prueba", "telefono": "070000000",
            "moneda": "USD", "zona_horaria": "America/Guayaquil", "hora_entrada": "14:00",
            "hora_salida": "11:00", "impuesto": "15.00", "cuenta_hospedaje_id": cuenta_id,
        }

    async def actualizar_parametros(self, datos: dict):
        return await self.client.put(f"{API}/parametros-hotel", json=datos, headers=self.admin)

    async def test_plan_de_cuentas_rechaza_duplicados_y_respeta_perfiles(self) -> None:
        cuenta_id = await self.crear_cuenta(codigo="  ing-01 ")
        datos = self.datos_cuenta()
        duplicado = await self.client.post(f"{API}/cuentas-contables", json=datos, headers=self.admin)
        self.assertEqual(duplicado.status_code, 409)
        invalida = await self.client.post(
            f"{API}/cuentas-contables", json={**datos, "clasificacion": "otra"}, headers=self.admin
        )
        self.assertEqual(invalida.status_code, 422)
        self.assertIn("ingreso o gasto", invalida.json()["detail"][0]["msg"])
        texto_nulo = await self.client.post(
            f"{API}/cuentas-contables", json={**datos, "codigo": "ING-02\x00"}, headers=self.admin
        )
        self.assertEqual(texto_nulo.status_code, 422)
        self.assertEqual(texto_nulo.json()["detail"][0]["loc"], ["body", "codigo"])
        await self.client.post(
            f"{API}/usuarios", json=self.datos_usuario("contador", "contabilidad"), headers=self.admin
        )
        contador = await self.login("contador")
        listado = await self.client.get(f"{API}/cuentas-contables", headers=contador)
        self.assertEqual(listado.status_code, 200)
        self.assertEqual([(c["id"], c["codigo"]) for c in listado.json()], [(cuenta_id, "ING-01")])
        alta = await self.client.post(f"{API}/cuentas-contables", json=datos, headers=contador)
        self.assertEqual(alta.status_code, 403)
        cambios = {"codigo": "ING-02", "clasificacion": "gasto"}
        modificada = await self.client.put(
            f"{API}/cuentas-contables/{cuenta_id}", json={**datos, **cambios}, headers=self.admin
        )
        self.assertEqual(modificada.status_code, 200)
        self.assertEqual(modificada.json()["clasificacion"], "gasto")

    async def test_parametros_validan_y_rechazan_cambios_parciales(self) -> None:
        self.assertEqual((await self.client.get(f"{API}/parametros-hotel", headers=self.admin)).status_code, 404)
        cuenta_id = await self.crear_cuenta()
        gasto_id = await self.crear_cuenta(codigo="GAS-01", clasificacion="gasto")
        inactiva_id = await self.crear_cuenta(codigo="ING-02", activo=False)
        datos = self.datos_parametros(cuenta_id)
        inicial = await self.actualizar_parametros(datos)
        self.assertEqual(inicial.status_code, 200, inicial.text)
        self.assertEqual(inicial.json()["impuesto"], "15.00")

        for cambio, estado in (
            ({"hora_entrada": "25:00"}, 422),
            ({"zona_horaria": "Zona/Incorrecta"}, 422),
            ({"impuesto": 101}, 422),
            ({"moneda": "ZZZ"}, 404),
            ({"cuenta_hospedaje_id": gasto_id}, 409),
            ({"cuenta_hospedaje_id": inactiva_id}, 409),
        ):
            respuesta = await self.actualizar_parametros({**datos, "nombre_comercial": "Cambio rechazado", **cambio})
            self.assertEqual(respuesta.status_code, estado, respuesta.text)
            if "hora_entrada" in cambio:
                self.assertIn("HH:MM", respuesta.json()["detail"][0]["msg"])
        consulta = await self.client.get(f"{API}/parametros-hotel", headers=self.admin)
        self.assertEqual(consulta.json(), inicial.json())

    async def test_movimiento_protege_historial_y_moneda_en_la_misma_transaccion(self) -> None:
        cuenta_id = await self.crear_cuenta()
        datos = self.datos_parametros(cuenta_id)
        self.assertEqual((await self.actualizar_parametros(datos)).status_code, 200)
        with Session(self.engine) as db:
            cuenta = preparar_cuenta_para_movimiento(db, "ingreso")
            self.assertEqual(cuenta.id, cuenta_id)
            db.rollback()

        datos["moneda"] = "EUR"
        self.assertEqual((await self.actualizar_parametros(datos)).status_code, 200)
        ruta = f"{API}/cuentas-contables/{cuenta_id}"
        cuenta_editada = {**self.datos_cuenta(), "codigo": "ING-03"}
        cambiada = await self.client.put(ruta, json=cuenta_editada, headers=self.admin)
        self.assertEqual(cambiada.status_code, 200)
        with Session(self.engine) as db:
            configurar_factura = preparar_operacion_monetaria(db)
            self.assertEqual(configurar_factura.moneda, "EUR")
            preparar_cuenta_para_movimiento(db, "ingreso")
            db.commit()

        bloqueada = await self.actualizar_parametros({**datos, "moneda": "USD"})
        self.assertEqual(bloqueada.status_code, 409)
        for cambio in ({"codigo": "ING-04"}, {"clasificacion": "gasto"}):
            bloqueada = await self.client.put(ruta, json={**cuenta_editada, **cambio}, headers=self.admin)
            self.assertEqual(bloqueada.status_code, 409)
        actualizada = await self.client.put(
            ruta, json={**cuenta_editada, "nombre": "Histórica", "activo": False}, headers=self.admin
        )
        self.assertEqual(actualizada.status_code, 200)
        self.assertTrue(actualizada.json()["tiene_movimientos"])
        self.assertFalse(actualizada.json()["activo"])
        with Session(self.engine) as db:
            with self.assertRaises(Conflicto):
                preparar_cuenta_para_movimiento(db, "ingreso")
