import os
import unittest
from unittest.mock import patch
from uuid import uuid4

from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.configuracion.model import ADMINISTRADOR
from app.configuracion.schema import UsuarioNuevo
from app.configuracion.service import crear_administrador_inicial
from app.database import create_database_engine
from app.main import create_app

API = "/api/v1"
CLAVE = "clave-de-pruebas"


class HabitacionesOpenAPITest(unittest.IsolatedAsyncioTestCase):
    async def test_documenta_rutas_de_habitaciones_en_swagger(self) -> None:
        api = create_app()
        async with AsyncClient(transport=ASGITransport(app=api), base_url="http://test") as client:
            schema = (await client.get("/openapi.json")).json()
            rutas = schema["paths"]
            self.assertIn(f"{API}/habitaciones", rutas)
            self.assertIn("get", rutas[f"{API}/habitaciones"])
            self.assertIn("post", rutas[f"{API}/habitaciones"])
            self.assertIn("409", rutas[f"{API}/habitaciones"]["post"]["responses"])
            self.assertIn(f"{API}/habitaciones/{{habitacion_id}}", rutas)
            self.assertIn(f"{API}/habitaciones/{{habitacion_id}}/estado", rutas)
            self.assertIn("patch", rutas[f"{API}/habitaciones/{{habitacion_id}}/estado"])


@unittest.skipUnless(os.getenv("HOTEL_TEST_DATABASE_URL"), "Define HOTEL_TEST_DATABASE_URL para probar PostgreSQL.")
class HabitacionesTest(unittest.IsolatedAsyncioTestCase):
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
                nombre_completo="Administrador de pruebas",
                nombre_usuario="admin",
                contrasena=CLAVE,
                perfil_codigo=ADMINISTRADOR,
                activo=True,
            )
            crear_administrador_inicial(db, datos)

    async def asyncSetUp(self) -> None:
        api = create_app(self.url)
        await self.enterAsyncContext(api.router.lifespan_context(api))
        self.client = await self.enterAsyncContext(AsyncClient(transport=ASGITransport(app=api), base_url="http://test"))
        self.admin = await self.login("admin")

    async def login(self, usuario: str) -> dict[str, str]:
        respuesta = await self.client.post(f"{API}/auth/login", json={
            "nombre_usuario": usuario,
            "contrasena": CLAVE,
        })
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        return {"Authorization": f"Bearer {respuesta.json()['token']}"}

    async def crear_personal(self, usuario: str, perfil: str) -> dict[str, str]:
        respuesta = await self.client.post(
            f"{API}/usuarios",
            json={
                "nombre_completo": f"Personal {perfil}",
                "nombre_usuario": usuario,
                "contrasena": CLAVE,
                "perfil_codigo": perfil,
                "activo": True,
            },
            headers=self.admin,
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        return await self.login(usuario)

    def datos_habitacion(self, **cambios) -> dict:
        base = {
            "numero": "204",
            "tipo": "Doble",
            "capacidad_maxima": 2,
            "tarifa_noche": "65.00",
            "estado_operativo": "habilitada",
        }
        return {**base, **cambios}

    async def test_registro_consulta_y_permisos_de_habitaciones(self) -> None:
        datos = self.datos_habitacion(numero="  204 ")
        self.assertEqual((await self.client.post(f"{API}/habitaciones", json=datos)).status_code, 401)
        self.assertEqual((await self.client.get(f"{API}/habitaciones")).status_code, 401)

        recepcion = await self.crear_personal("recepcion", "recepcionista")
        self.assertEqual((await self.client.post(f"{API}/habitaciones", json=datos, headers=recepcion)).status_code, 403)

        creada = await self.client.post(f"{API}/habitaciones", json=datos, headers=self.admin)
        self.assertEqual(creada.status_code, 201, creada.text)
        cuerpo = creada.json()
        self.assertEqual(cuerpo["numero"], "204")
        self.assertEqual(cuerpo["tipo"], "Doble")
        self.assertEqual(cuerpo["capacidad_maxima"], 2)
        self.assertEqual(cuerpo["tarifa_noche"], "65.00")
        self.assertEqual(cuerpo["estado_operativo"], "habilitada")

        listado = await self.client.get(f"{API}/habitaciones", headers=recepcion)
        self.assertEqual(listado.status_code, 200)
        self.assertEqual(listado.json(), [cuerpo])

        detalle = await self.client.get(f"{API}/habitaciones/{cuerpo['id']}", headers=recepcion)
        self.assertEqual(detalle.status_code, 200)
        self.assertEqual(detalle.json(), cuerpo)

        inexistente = await self.client.get(f"{API}/habitaciones/9999", headers=recepcion)
        self.assertEqual(inexistente.status_code, 404)

    async def test_rechaza_numero_duplicado_y_datos_invalidos(self) -> None:
        primera = await self.client.post(f"{API}/habitaciones", json=self.datos_habitacion(numero="102a"), headers=self.admin)
        self.assertEqual(primera.status_code, 201, primera.text)
        self.assertEqual(primera.json()["numero"], "102A")

        duplicada = await self.client.post(f"{API}/habitaciones", json=self.datos_habitacion(numero=" 102A "), headers=self.admin)
        self.assertEqual(duplicada.status_code, 409)

        casos_invalidos = (
            ({"capacidad_maxima": 0}, "mayor que 0"),
            ({"capacidad_maxima": -2}, "mayor que 0"),
            ({"tarifa_noche": "0.00"}, "mayor que 0.00"),
            ({"tarifa_noche": "-10.00"}, "mayor que 0.00"),
            ({"tarifa_noche": "65.125"}, "dos decimales"),
            ({"estado_operativo": "ocupada"}, "fuera_de_servicio"),
            ({"numero": "205\x00"}, "caracteres nulos"),
        )
        for cambio, fragmento_mensaje in casos_invalidos:
            respuesta = await self.client.post(
                f"{API}/habitaciones",
                json={**self.datos_habitacion(numero="205"), **cambio},
                headers=self.admin,
            )
            self.assertEqual(respuesta.status_code, 422, respuesta.text)
            self.assertIn(fragmento_mensaje, respuesta.json()["detail"][0]["msg"])

    async def test_cambio_de_estado_y_bloqueo_por_reservas_en_conflicto(self) -> None:
        creada = await self.client.post(f"{API}/habitaciones", json=self.datos_habitacion(), headers=self.admin)
        self.assertEqual(creada.status_code, 201, creada.text)
        habitacion_id = creada.json()["id"]

        recepcion = await self.crear_personal("recepcion", "recepcionista")
        denegado = await self.client.patch(
            f"{API}/habitaciones/{habitacion_id}/estado",
            json={"estado_operativo": "mantenimiento"},
            headers=recepcion,
        )
        self.assertEqual(denegado.status_code, 403)

        inexistente = await self.client.patch(
            f"{API}/habitaciones/9999/estado",
            json={"estado_operativo": "mantenimiento"},
            headers=self.admin,
        )
        self.assertEqual(inexistente.status_code, 404)

        with patch(
            "app.habitaciones.service.consultar_reservas_vigentes_en_conflicto",
            return_value=["RES-0001", "RES-0002"],
        ):
            bloqueado = await self.client.patch(
                f"{API}/habitaciones/{habitacion_id}/estado",
                json={"estado_operativo": "mantenimiento"},
                headers=self.admin,
            )
            self.assertEqual(bloqueado.status_code, 409, bloqueado.text)
            self.assertIn("RES-0001", bloqueado.json()["detail"])
            self.assertIn("RES-0002", bloqueado.json()["detail"])

        consulta = await self.client.get(f"{API}/habitaciones/{habitacion_id}", headers=self.admin)
        self.assertEqual(consulta.json()["estado_operativo"], "habilitada")

        for nuevo_estado in ("mantenimiento", "fuera_de_servicio", "habilitada"):
            actualizado = await self.client.patch(
                f"{API}/habitaciones/{habitacion_id}/estado",
                json={"estado_operativo": nuevo_estado},
                headers=self.admin,
            )
            self.assertEqual(actualizado.status_code, 200, actualizado.text)
            self.assertEqual(actualizado.json()["estado_operativo"], nuevo_estado)
