import asyncio
from datetime import date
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

from app.clientes.model import Cliente
from app.configuracion.model import ADMINISTRADOR
from app.configuracion.schema import UsuarioNuevo
from app.configuracion.service import crear_administrador_inicial
from app.database import create_database_engine
from app.main import create_app
from app.reservas.model import Reserva

API = "/api/v1"
CLAVE = "clave-de-pruebas"


class ReservasOpenAPITest(unittest.IsolatedAsyncioTestCase):
    async def test_documenta_rutas_de_reservas_en_swagger(self) -> None:
        api = create_app()
        async with AsyncClient(transport=ASGITransport(app=api), base_url="http://test") as client:
            schema = (await client.get("/openapi.json")).json()
            rutas = schema["paths"]
            self.assertIn(f"{API}/reservas", rutas)
            self.assertIn("get", rutas[f"{API}/reservas"])
            self.assertIn("post", rutas[f"{API}/reservas"])
            self.assertIn("409", rutas[f"{API}/reservas"]["post"]["responses"])
            self.assertIn(f"{API}/reservas/{{reserva_id}}", rutas)
            self.assertIn("get", rutas[f"{API}/reservas/{{reserva_id}}"])
            self.assertIn(f"{API}/reservas/{{reserva_id}}/cancelar", rutas)
            self.assertIn("post", rutas[f"{API}/reservas/{{reserva_id}}/cancelar"])
            self.assertIn(f"{API}/reservas/{{reserva_id}}/check-in", rutas)
            self.assertIn("post", rutas[f"{API}/reservas/{{reserva_id}}/check-in"])
            self.assertIn(f"{API}/reservas/{{reserva_id}}/check-out", rutas)
            self.assertIn("post", rutas[f"{API}/reservas/{{reserva_id}}/check-out"])

    def test_modelo_reserva_detecta_solapamiento(self) -> None:
        reserva = Reserva(fecha_entrada=date(2026, 12, 10), fecha_salida=date(2026, 12, 12))
        self.assertFalse(reserva.se_solapa_con(date(2026, 12, 12), date(2026, 12, 14)))
        self.assertTrue(reserva.se_solapa_con(date(2026, 12, 11), date(2026, 12, 13)))


@unittest.skipUnless(os.getenv("HOTEL_TEST_DATABASE_URL"), "Define HOTEL_TEST_DATABASE_URL para probar PostgreSQL.")
class ReservasTest(unittest.IsolatedAsyncioTestCase):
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
            db.add_all([
                Cliente(tipo_documento="CEDULA", numero_documento="0000000001",
                        nombre_completo="Cliente Uno", telefono="070000001"),
                Cliente(tipo_documento="CEDULA", numero_documento="0000000002",
                        nombre_completo="Cliente Dos", telefono="070000002"),
            ])
            db.commit()

    async def asyncSetUp(self) -> None:
        api = create_app(self.url)
        await self.enterAsyncContext(api.router.lifespan_context(api))
        self.client = await self.enterAsyncContext(AsyncClient(transport=ASGITransport(app=api), base_url="http://test"))
        self.admin = await self.login("admin")
        await self.configurar_hotel()

    async def login(self, usuario: str) -> dict[str, str]:
        respuesta = await self.client.post(f"{API}/auth/login", json={
            "nombre_usuario": usuario,
            "contrasena": CLAVE,
        })
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        return {"Authorization": f"Bearer {respuesta.json()['token']}"}

    async def crear_personal(self, usuario: str, perfil: str) -> tuple[int, dict[str, str]]:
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
        return respuesta.json()["id"], await self.login(usuario)

    async def configurar_hotel(self) -> None:
        cuenta = await self.client.post(
            f"{API}/cuentas-contables",
            json={
                "codigo": "ING-01",
                "nombre": "Ingresos por hospedaje",
                "clasificacion": "ingreso",
                "activo": True,
            },
            headers=self.admin,
        )
        self.assertEqual(cuenta.status_code, 201, cuenta.text)
        parametros = await self.client.put(
            f"{API}/parametros-hotel",
            json={
                "nombre_comercial": "Hotel de prueba",
                "direccion": "Dirección de prueba",
                "telefono": "070000000",
                "moneda": "USD",
                "zona_horaria": "America/Guayaquil",
                "hora_entrada": "14:00",
                "hora_salida": "11:00",
                "impuesto": "15.00",
                "cuenta_hospedaje_id": cuenta.json()["id"],
            },
            headers=self.admin,
        )
        self.assertEqual(parametros.status_code, 200, parametros.text)

    async def crear_habitacion(
        self,
        numero: str = "102",
        tipo: str = "Doble",
        capacidad_maxima: int = 2,
        tarifa_noche: str = "50.00",
        estado_operativo: str = "habilitada",
    ) -> int:
        respuesta = await self.client.post(
            f"{API}/habitaciones",
            json={
                "numero": numero,
                "tipo": tipo,
                "capacidad_maxima": capacidad_maxima,
                "tarifa_noche": tarifa_noche,
                "estado_operativo": estado_operativo,
            },
            headers=self.admin,
        )
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        return respuesta.json()["id"]

    async def test_crear_consultar_reservas_y_permisos(self) -> None:
        habitacion_id = await self.crear_habitacion(numero="102", tarifa_noche="50.00")
        mantenimiento_id = await self.crear_habitacion(numero="103", estado_operativo="mantenimiento")
        recepcion_id, recepcion = await self.crear_personal("recepcion", "recepcionista")
        _, contabilidad = await self.crear_personal("contador", "contabilidad")

        payload = {
            "cliente_titular_id": 1,
            "habitacion_id": habitacion_id,
            "fecha_entrada": "2026-12-15",
            "fecha_salida": "2026-12-17",
        }
        self.assertEqual((await self.client.post(f"{API}/reservas", json=payload)).status_code, 401)
        self.assertEqual((await self.client.post(f"{API}/reservas", json=payload, headers=self.admin)).status_code, 403)
        self.assertEqual((await self.client.post(f"{API}/reservas", json=payload, headers=contabilidad)).status_code, 403)

        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date(2026, 12, 10)):
            sin_cliente = await self.client.post(
                f"{API}/reservas", json={**payload, "cliente_titular_id": 999}, headers=recepcion
            )
            self.assertEqual(sin_cliente.status_code, 404)

            invalida_pasada = await self.client.post(
                f"{API}/reservas",
                json={**payload, "fecha_entrada": "2026-12-09"},
                headers=recepcion,
            )
            self.assertEqual(invalida_pasada.status_code, 422)

            invalida_rango = await self.client.post(
                f"{API}/reservas",
                json={**payload, "fecha_salida": "2026-12-15"},
                headers=recepcion,
            )
            self.assertEqual(invalida_rango.status_code, 422)

            en_mantenimiento = await self.client.post(
                f"{API}/reservas",
                json={**payload, "habitacion_id": mantenimiento_id},
                headers=recepcion,
            )
            self.assertEqual(en_mantenimiento.status_code, 409)

            creada = await self.client.post(f"{API}/reservas", json=payload, headers=recepcion)
            self.assertEqual(creada.status_code, 201, creada.text)
            cuerpo = creada.json()
            self.assertEqual(cuerpo["codigo_reserva"], "RES-0001")
            self.assertEqual(cuerpo["estado"], "confirmada")
            self.assertEqual(cuerpo["noches"], 2)
            self.assertEqual(cuerpo["tarifa_aplicada"], "50.00")
            self.assertEqual(cuerpo["total_estimado"], "100.00")
            self.assertEqual(cuerpo["usuario_registro_id"], recepcion_id)

            listado = await self.client.get(
                f"{API}/reservas",
                params={"cliente_titular_id": 1, "estado": "confirmada"},
                headers=contabilidad,
            )
            self.assertEqual(listado.status_code, 200)
            self.assertEqual([r["codigo_reserva"] for r in listado.json()], ["RES-0001"])

            detalle = await self.client.get(f"{API}/reservas/{cuerpo['id']}", headers=self.admin)
            self.assertEqual(detalle.status_code, 200)
            self.assertEqual(detalle.json(), cuerpo)

            inexistente = await self.client.get(f"{API}/reservas/9999", headers=self.admin)
            self.assertEqual(inexistente.status_code, 404)

    async def test_solicitudes_simultaneas_evitan_doble_asignacion(self) -> None:
        habitacion_id = await self.crear_habitacion(numero="102", tarifa_noche="50.00")
        _, recepcion1 = await self.crear_personal("recepcion1", "recepcionista")
        _, recepcion2 = await self.crear_personal("recepcion2", "recepcionista")

        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date(2026, 12, 10)):
            respuestas = await asyncio.gather(
                self.client.post(
                    f"{API}/reservas",
                    json={
                        "cliente_titular_id": 1,
                        "habitacion_id": habitacion_id,
                        "fecha_entrada": "2026-12-15",
                        "fecha_salida": "2026-12-17",
                    },
                    headers=recepcion1,
                ),
                self.client.post(
                    f"{API}/reservas",
                    json={
                        "cliente_titular_id": 2,
                        "habitacion_id": habitacion_id,
                        "fecha_entrada": "2026-12-16",
                        "fecha_salida": "2026-12-18",
                    },
                    headers=recepcion2,
                ),
            )
            self.assertEqual(sorted(r.status_code for r in respuestas), [201, 409])

    async def test_integracion_real_con_disponibilidad_y_mantenimiento(self) -> None:
        habitacion_id = await self.crear_habitacion(numero="204", tarifa_noche="65.00")
        _, recepcion = await self.crear_personal("recepcion", "recepcionista")

        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date(2026, 12, 5)):
            creada = await self.client.post(
                f"{API}/reservas",
                json={
                    "cliente_titular_id": 1,
                    "habitacion_id": habitacion_id,
                    "fecha_entrada": "2026-12-10",
                    "fecha_salida": "2026-12-12",
                },
                headers=recepcion,
            )
            self.assertEqual(creada.status_code, 201, creada.text)
            codigo = creada.json()["codigo_reserva"]

            disponible_contigua = await self.client.get(
                f"{API}/habitaciones/disponibilidad",
                params={"fecha_entrada": "2026-12-12", "fecha_salida": "2026-12-14"},
                headers=recepcion,
            )
            self.assertEqual([h["numero"] for h in disponible_contigua.json()["habitaciones"]], ["204"])

            ocupada_solapada = await self.client.get(
                f"{API}/habitaciones/disponibilidad",
                params={"fecha_entrada": "2026-12-11", "fecha_salida": "2026-12-13"},
                headers=recepcion,
            )
            self.assertEqual(ocupada_solapada.json()["habitaciones"], [])

            reserva_contigua = await self.client.post(
                f"{API}/reservas",
                json={
                    "cliente_titular_id": 2,
                    "habitacion_id": habitacion_id,
                    "fecha_entrada": "2026-12-12",
                    "fecha_salida": "2026-12-14",
                },
                headers=recepcion,
            )
            self.assertEqual(reserva_contigua.status_code, 201, reserva_contigua.text)

            bloqueo_mantenimiento = await self.client.patch(
                f"{API}/habitaciones/{habitacion_id}/estado",
                json={"estado_operativo": "mantenimiento"},
                headers=self.admin,
            )
            self.assertEqual(bloqueo_mantenimiento.status_code, 409, bloqueo_mantenimiento.text)
            self.assertIn(codigo, bloqueo_mantenimiento.json()["detail"])

    async def test_cancelacion_libera_fechas_conserva_historial_y_respeta_factura_vigente(self) -> None:
        habitacion_id = await self.crear_habitacion(numero="102", tarifa_noche="50.00")
        _, recepcion = await self.crear_personal("recepcion", "recepcionista")
        _, contabilidad = await self.crear_personal("contador", "contabilidad")

        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date(2026, 12, 10)):
            creada = await self.client.post(
                f"{API}/reservas",
                json={
                    "cliente_titular_id": 1,
                    "habitacion_id": habitacion_id,
                    "fecha_entrada": "2026-12-20",
                    "fecha_salida": "2026-12-22",
                },
                headers=recepcion,
            )
            self.assertEqual(creada.status_code, 201, creada.text)
            reserva_id = creada.json()["id"]
            codigo = creada.json()["codigo_reserva"]

            denegado = await self.client.post(
                f"{API}/reservas/{reserva_id}/cancelar",
                json={"motivo": "Solicitud del cliente"},
                headers=contabilidad,
            )
            self.assertEqual(denegado.status_code, 403)

            motivo_vacio = await self.client.post(
                f"{API}/reservas/{reserva_id}/cancelar",
                json={"motivo": "   "},
                headers=recepcion,
            )
            self.assertEqual(motivo_vacio.status_code, 422)
            self.assertIn("motivo de la cancelación", motivo_vacio.json()["detail"][0]["msg"])

            with patch("app.reservas.service.tiene_factura_vigente", return_value=True):
                con_factura = await self.client.post(
                    f"{API}/reservas/{reserva_id}/cancelar",
                    json={"motivo": "Solicitud del cliente"},
                    headers=self.admin,
                )
                self.assertEqual(con_factura.status_code, 409)
                self.assertIn("factura emitida vigente", con_factura.json()["detail"])

            cancelada = await self.client.post(
                f"{API}/reservas/{reserva_id}/cancelar",
                json={"motivo": "  Solicitud del cliente  "},
                headers=self.admin,
            )
            self.assertEqual(cancelada.status_code, 200, cancelada.text)
            cuerpo = cancelada.json()
            self.assertEqual(cuerpo["estado"], "cancelada")
            self.assertEqual(cuerpo["motivo_cancelacion"], "Solicitud del cliente")
            self.assertIsNotNone(cuerpo["usuario_cancelacion_id"])
            self.assertIsNotNone(cuerpo["fecha_cancelacion"])

            repetida = await self.client.post(
                f"{API}/reservas/{reserva_id}/cancelar",
                json={"motivo": "Otro intento"},
                headers=recepcion,
            )
            self.assertEqual(repetida.status_code, 409)

            checkin_cancelada = await self.client.post(
                f"{API}/reservas/{reserva_id}/check-in",
                headers=recepcion,
            )
            self.assertEqual(checkin_cancelada.status_code, 409)

            historial = await self.client.get(
                f"{API}/reservas",
                params={"cliente_titular_id": 1, "estado": "cancelada"},
                headers=recepcion,
            )
            self.assertEqual([r["codigo_reserva"] for r in historial.json()], [codigo])

            disponible = await self.client.get(
                f"{API}/habitaciones/disponibilidad",
                params={"fecha_entrada": "2026-12-20", "fecha_salida": "2026-12-22"},
                headers=recepcion,
            )
            self.assertEqual([h["numero"] for h in disponible.json()["habitaciones"]], ["102"])

            nueva_reserva = await self.client.post(
                f"{API}/reservas",
                json={
                    "cliente_titular_id": 2,
                    "habitacion_id": habitacion_id,
                    "fecha_entrada": "2026-12-20",
                    "fecha_salida": "2026-12-22",
                },
                headers=recepcion,
            )
            self.assertEqual(nueva_reserva.status_code, 201, nueva_reserva.text)

    async def test_estadia_check_in_y_check_out_cumple_reglas_de_estado(self) -> None:
        habitacion_id = await self.crear_habitacion(numero="204", tarifa_noche="65.00")
        _, recepcion = await self.crear_personal("recepcion", "recepcionista")

        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date(2026, 12, 10)):
            creada = await self.client.post(
                f"{API}/reservas",
                json={
                    "cliente_titular_id": 1,
                    "habitacion_id": habitacion_id,
                    "fecha_entrada": "2026-12-10",
                    "fecha_salida": "2026-12-12",
                },
                headers=recepcion,
            )
            self.assertEqual(creada.status_code, 201, creada.text)
            reserva_id = creada.json()["id"]
            codigo = creada.json()["codigo_reserva"]

            admin_denegado = await self.client.post(f"{API}/reservas/{reserva_id}/check-in", headers=self.admin)
            self.assertEqual(admin_denegado.status_code, 403)

            checkout_prematuro = await self.client.post(f"{API}/reservas/{reserva_id}/check-out", headers=recepcion)
            self.assertEqual(checkout_prematuro.status_code, 409)

            sin_huespedes = await self.client.post(f"{API}/reservas/{reserva_id}/check-in", headers=recepcion)
            self.assertEqual(sin_huespedes.status_code, 409)
            self.assertIn("huésped vinculado", sin_huespedes.json()["detail"])

            huesped = {
                "reserva_id": reserva_id,
                "nombre_completo": "Huésped Uno",
                "documento": "0000000101",
                "nacionalidad": "Ecuatoriana",
            }
            self.assertEqual((await self.client.post(f"{API}/huespedes", json=huesped)).status_code, 401)
            vinculado = await self.client.post(f"{API}/huespedes", json=huesped, headers=recepcion)
            self.assertEqual(vinculado.status_code, 201, vinculado.text)
            self.assertIsNone(vinculado.json()["cliente_id"])
            lista = await self.client.get(f"{API}/huespedes/reserva/{reserva_id}", headers=recepcion)
            self.assertEqual([datos["id"] for datos in lista.json()], [vinculado.json()["id"]])
            dos_alta = await asyncio.gather(*(
                self.client.post(
                    f"{API}/huespedes", json={**huesped, "documento": documento}, headers=recepcion
                )
                for documento in ("0000000102", "0000000103")
            ))
            self.assertEqual(sorted(respuesta.status_code for respuesta in dos_alta), [201, 409])
            en_curso = await self.client.post(f"{API}/reservas/{reserva_id}/check-in", headers=recepcion)
            self.assertEqual(en_curso.status_code, 200, en_curso.text)
            self.assertEqual(en_curso.json()["estado"], "en_curso")

            cancelar_en_curso = await self.client.post(
                f"{API}/reservas/{reserva_id}/cancelar",
                json={"motivo": "Intento inválido"},
                headers=self.admin,
            )
            self.assertEqual(cancelar_en_curso.status_code, 409)

            mantenimiento_en_curso = await self.client.patch(
                f"{API}/habitaciones/{habitacion_id}/estado",
                json={"estado_operativo": "mantenimiento"},
                headers=self.admin,
            )
            self.assertEqual(mantenimiento_en_curso.status_code, 409)
            self.assertIn(codigo, mantenimiento_en_curso.json()["detail"])

            finalizada = await self.client.post(f"{API}/reservas/{reserva_id}/check-out", headers=recepcion)
            self.assertEqual(finalizada.status_code, 200, finalizada.text)
            self.assertEqual(finalizada.json()["estado"], "finalizada")

            for ruta, cuerpo_json in (
                (f"{API}/reservas/{reserva_id}/check-in", None),
                (f"{API}/reservas/{reserva_id}/check-out", None),
                (f"{API}/reservas/{reserva_id}/cancelar", {"motivo": "Ya finalizada"}),
            ):
                bloqueado = await self.client.post(ruta, json=cuerpo_json, headers=recepcion)
                self.assertEqual(bloqueado.status_code, 409, bloqueado.text)

            detalle = await self.client.get(f"{API}/reservas/{reserva_id}", headers=self.admin)
            self.assertEqual(detalle.status_code, 200)
            self.assertEqual(detalle.json()["estado"], "finalizada")
            historial = await self.client.get(
                f"{API}/clientes/1/historial", params={"estado": "finalizada"}, headers=recepcion
            )
            self.assertEqual(historial.status_code, 200, historial.text)
            self.assertEqual([reserva["id"] for reserva in historial.json()["reservas"]], [reserva_id])
            cambio_documento = await self.client.put(
                f"{API}/clientes/1", json={"numero_documento": "0000000100"}, headers=recepcion
            )
            self.assertEqual(cambio_documento.status_code, 409)

    async def test_clientes_registro_busqueda_y_actualizacion(self) -> None:
        _, recepcion = await self.crear_personal("recepcion", "recepcionista")
        datos = {
            "nombre_completo": "Hotel de prueba",
            "tipo_documento": "ruc",
            "numero_documento": "9876543210123",
            "telefono": "070000003",
            "direccion": "Calle de prueba",
        }
        self.assertEqual((await self.client.get(f"{API}/clientes")).status_code, 401)
        incorrecto = await self.client.post(
            f"{API}/clientes", json={**datos, "correo": "correo-invalido"}, headers=recepcion
        )
        self.assertEqual(incorrecto.status_code, 422)
        nuevo = await self.client.post(f"{API}/clientes", json=datos, headers=recepcion)
        self.assertEqual(nuevo.status_code, 201, nuevo.text)
        cliente_id = nuevo.json()["id"]
        repetido = await self.client.post(
            f"{API}/clientes", json={**datos, "numero_documento": " 9876543210123 "}, headers=recepcion
        )
        self.assertEqual(repetido.status_code, 409)
        listado = await self.client.get(f"{API}/clientes", params={"nombre": "de prueba"}, headers=recepcion)
        self.assertEqual([cliente["id"] for cliente in listado.json()], [cliente_id])
        editado = await self.client.put(
            f"{API}/clientes/{cliente_id}", json={"telefono": "070000099"}, headers=recepcion
        )
        self.assertEqual(editado.status_code, 200, editado.text)
        self.assertEqual(editado.json()["telefono"], "070000099")
