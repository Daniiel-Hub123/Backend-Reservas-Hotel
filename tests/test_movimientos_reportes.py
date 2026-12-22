import asyncio
import os
import unittest
from datetime import date, datetime
from unittest.mock import patch
from uuid import uuid4
from zoneinfo import ZoneInfo

from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.clientes.model import Cliente
from app.configuracion.model import ADMINISTRADOR, CONTABILIDAD, RECEPCIONISTA
from app.configuracion.schema import UsuarioNuevo
from app.configuracion.service import crear_administrador_inicial
from app.database import create_database_engine
from app.main import create_app

API = "/api/v1"
CLAVE = "clave-de-pruebas"
HOY_PRUEBAS = date(2026, 12, 10)


def hoy_hotel() -> date:
    return datetime.now(ZoneInfo("America/Guayaquil")).date()


class MovimientosReportesOpenAPITest(unittest.TestCase):
    def test_las_rutas_se_documentan_con_autenticacion_y_errores(self) -> None:
        rutas = create_app().openapi()["paths"]
        for ruta, metodo, errores in (
            (f"{API}/movimientos", "get", ("401", "403", "422")),
            (f"{API}/movimientos/gastos", "post", ("401", "403", "404", "409", "422")),
            (f"{API}/movimientos/{{movimiento_id}}", "get", ("401", "403", "404")),
            (f"{API}/movimientos/{{movimiento_id}}/reverso", "post", ("401", "403", "404", "409", "422")),
            (f"{API}/reportes/libro-diario", "get", ("401", "403", "422")),
            (f"{API}/reportes/huespedes", "get", ("401", "403", "404", "422")),
            (f"{API}/reportes/ocupacion", "get", ("401", "403", "409", "422")),
        ):
            operacion = rutas[ruta][metodo]
            self.assertEqual(operacion["security"], [{"HTTPBearer": []}], ruta)
            for codigo in errores:
                self.assertIn(codigo, operacion["responses"], f"{metodo} {ruta} {codigo}")


@unittest.skipUnless(os.getenv("HOTEL_TEST_DATABASE_URL"), "Define HOTEL_TEST_DATABASE_URL para probar PostgreSQL.")
class MovimientosReportesTest(unittest.IsolatedAsyncioTestCase):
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
            crear_administrador_inicial(db, UsuarioNuevo(
                nombre_completo="Administrador de pruebas", nombre_usuario="admin",
                contrasena=CLAVE, perfil_codigo=ADMINISTRADOR, activo=True,
            ))
            db.add(Cliente(tipo_documento="CEDULA", numero_documento="0000000001",
                           nombre_completo="Cliente Uno", telefono="070000001"))
            db.commit()

    async def asyncSetUp(self) -> None:
        api = create_app(self.url)
        await self.enterAsyncContext(api.router.lifespan_context(api))
        self.client = await self.enterAsyncContext(AsyncClient(transport=ASGITransport(app=api), base_url="http://test"))
        self.admin = await self.login("admin")
        _, self.recepcion = await self.crear_personal("recepcion", RECEPCIONISTA)
        _, self.contador = await self.crear_personal("contador", CONTABILIDAD)
        await self.configurar_hotel()

    # ----- utilidades -----

    async def login(self, usuario: str) -> dict[str, str]:
        respuesta = await self.client.post(f"{API}/auth/login", json={"nombre_usuario": usuario, "contrasena": CLAVE})
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        return {"Authorization": f"Bearer {respuesta.json()['token']}"}

    async def crear_personal(self, usuario: str, perfil: str) -> tuple[int, dict[str, str]]:
        respuesta = await self.client.post(f"{API}/usuarios", json={
            "nombre_completo": f"Personal {perfil}", "nombre_usuario": usuario,
            "contrasena": CLAVE, "perfil_codigo": perfil, "activo": True,
        }, headers=self.admin)
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        return respuesta.json()["id"], await self.login(usuario)

    async def crear_cuenta(self, codigo: str, clasificacion: str, activo: bool = True) -> int:
        respuesta = await self.client.post(f"{API}/cuentas-contables", json={
            "codigo": codigo, "nombre": f"Cuenta {codigo}", "clasificacion": clasificacion, "activo": activo,
        }, headers=self.admin)
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        return respuesta.json()["id"]

    async def configurar_hotel(self) -> None:
        self.cuenta_ingreso = await self.crear_cuenta("ING-01", "ingreso")
        self.cuenta_gasto = await self.crear_cuenta("GAS-01", "gasto")
        respuesta = await self.client.put(f"{API}/parametros-hotel", json={
            "nombre_comercial": "Hotel de prueba", "direccion": "Dirección de prueba", "telefono": "070000000",
            "moneda": "USD", "zona_horaria": "America/Guayaquil", "hora_entrada": "14:00", "hora_salida": "11:00",
            "impuesto": "15.00", "cuenta_hospedaje_id": self.cuenta_ingreso,
        }, headers=self.admin)
        self.assertEqual(respuesta.status_code, 200, respuesta.text)

    async def crear_habitacion(self, numero: str, tipo: str = "Doble", tarifa: str = "55.00",
                               estado: str = "habilitada") -> int:
        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=HOY_PRUEBAS):
            respuesta = await self.client.post(f"{API}/habitaciones", json={
                "numero": numero, "tipo": tipo, "capacidad_maxima": 2, "tarifa_noche": tarifa, "estado_operativo": estado,
            }, headers=self.admin)
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        return respuesta.json()["id"]

    async def crear_reserva(self, habitacion_id: int, entrada: str, salida: str, huesped: str | None = None) -> dict:
        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=HOY_PRUEBAS):
            respuesta = await self.client.post(f"{API}/reservas", json={
                "cliente_titular_id": 1, "habitacion_id": habitacion_id,
                "fecha_entrada": entrada, "fecha_salida": salida,
            }, headers=self.recepcion)
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        reserva = respuesta.json()
        if huesped is not None:
            alta = await self.client.post(f"{API}/huespedes", json={
                "reserva_id": reserva["id"], "nombre_completo": huesped, "documento": f"DOC-{reserva['id']:05d}",
                "nacionalidad": "Ecuatoriana",
            }, headers=self.recepcion)
            self.assertEqual(alta.status_code, 201, alta.text)
        return reserva

    async def estadia_en_curso(self, habitacion_id: int, entrada: str, salida: str, huesped: str) -> dict:
        reserva = await self.crear_reserva(habitacion_id, entrada, salida, huesped)
        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date.fromisoformat(entrada)):
            respuesta = await self.client.post(f"{API}/reservas/{reserva['id']}/check-in", headers=self.recepcion)
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        return reserva

    async def factura_de_126_50(self) -> dict:
        """Dos noches a 55,00 más 15 % de impuesto: 126,50."""
        habitacion = await self.crear_habitacion("101")
        reserva = await self.crear_reserva(habitacion, "2026-12-10", "2026-12-12")
        respuesta = await self.client.post(f"{API}/reservas/{reserva['id']}/factura", headers=self.recepcion)
        self.assertEqual(respuesta.status_code, 201, respuesta.text)
        self.assertEqual(respuesta.json()["total"], "126.50")
        return {**respuesta.json(), "codigo_reserva": reserva["codigo_reserva"]}

    async def pagar(self, factura_id: int, importe: str = "50.00", referencia: str = "TX-001"):
        return await self.client.post(f"{API}/facturas/{factura_id}/pagos", json={
            "forma_pago": "tarjeta", "referencia": referencia, "importe": importe,
        }, headers=self.recepcion)

    async def registrar_gasto(self, **cambios):
        datos = {
            "fecha": hoy_hotel().isoformat(), "concepto": "Compra de artículos de limpieza", "importe": "35.00",
            "cuenta_id": self.cuenta_gasto, "proveedor": "Limpieza SA", "comprobante": "001-001-000123",
        }
        return await self.client.post(f"{API}/movimientos/gastos", json={**datos, **cambios}, headers=self.contador)

    async def movimientos(self, **filtros) -> list[dict]:
        respuesta = await self.client.get(f"{API}/movimientos", params=filtros, headers=self.contador)
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        return respuesta.json()

    async def libro(self, inicio: date, fin: date):
        return await self.client.get(f"{API}/reportes/libro-diario", params={
            "fecha_inicio": inicio.isoformat(), "fecha_fin": fin.isoformat(),
        }, headers=self.contador)

    # ----- BE-09 · ingresos -----

    async def test_cada_pago_genera_un_unico_ingreso(self) -> None:
        factura = await self.factura_de_126_50()
        pago = await self.pagar(factura["id"], "50.00", "TX-001")
        self.assertEqual(pago.status_code, 201, pago.text)

        ingresos = await self.movimientos(tipo="ingreso")
        self.assertEqual(len(ingresos), 1)
        ingreso = ingresos[0]
        self.assertEqual(ingreso["importe"], "50.00")
        self.assertEqual(ingreso["referencia"], "TX-001")
        self.assertEqual(ingreso["concepto"], f"Cobro factura N.º {factura['numero']} – reserva {factura['codigo_reserva']}")
        self.assertEqual(ingreso["cuenta_id"], self.cuenta_ingreso)
        self.assertEqual(ingreso["pago_id"], pago.json()["id"])
        self.assertEqual(ingreso["factura_id"], factura["id"])
        self.assertEqual(ingreso["reserva_id"], factura["reserva_id"])
        self.assertEqual(ingreso["fecha"], hoy_hotel().isoformat())

        # Repetir la referencia no crea otro pago ni otro ingreso.
        repetido = await self.pagar(factura["id"], "10.00", "TX-001")
        self.assertEqual(repetido.status_code, 409)
        self.assertEqual(len(await self.movimientos(tipo="ingreso")), 1)

        # El ingreso aparece en el libro diario del día del pago como haber.
        libro = (await self.libro(hoy_hotel(), hoy_hotel())).json()
        self.assertEqual([(l["tipo"], l["debe"], l["haber"]) for l in libro["lineas"]], [("ingreso", "0.00", "50.00")])
        self.assertEqual(libro["total_haber"], "50.00")

    async def test_pago_en_efectivo_usa_una_referencia_generada(self) -> None:
        factura = await self.factura_de_126_50()
        pago = await self.client.post(f"{API}/facturas/{factura['id']}/pagos", json={
            "forma_pago": "efectivo", "importe": "20.00",
        }, headers=self.recepcion)
        self.assertEqual(pago.status_code, 201, pago.text)
        ingreso = (await self.movimientos(tipo="ingreso"))[0]
        self.assertEqual(ingreso["referencia"], f"PAGO-{pago.json()['id']}")

    async def test_si_no_hay_cuenta_de_ingreso_activa_no_se_guarda_ni_pago_ni_ingreso(self) -> None:
        factura = await self.factura_de_126_50()
        baja = await self.client.put(f"{API}/cuentas-contables/{self.cuenta_ingreso}", json={
            "codigo": "ING-01", "nombre": "Cuenta ING-01", "clasificacion": "ingreso", "activo": False,
        }, headers=self.admin)
        self.assertEqual(baja.status_code, 200, baja.text)

        pago = await self.pagar(factura["id"])
        self.assertEqual(pago.status_code, 409, pago.text)
        self.assertEqual(await self.movimientos(), [])
        facturas = (await self.client.get(f"{API}/facturas", headers=self.contador)).json()
        self.assertEqual(facturas[0]["saldo"], "126.50")

    async def test_anular_un_pago_registra_el_reverso_del_ingreso(self) -> None:
        factura = await self.factura_de_126_50()
        pago = (await self.pagar(factura["id"])).json()
        anulacion = await self.client.post(
            f"{API}/facturas/{factura['id']}/pagos/{pago['id']}/anular",
            json={"motivo": "Cobro duplicado"}, headers=self.admin,
        )
        self.assertEqual(anulacion.status_code, 200, anulacion.text)

        movimientos = await self.movimientos()
        self.assertEqual([m["tipo"] for m in movimientos], ["ingreso", "reverso"])
        ingreso, reverso = movimientos
        self.assertEqual(reverso["importe"], "-50.00")
        self.assertEqual(reverso["cuenta_id"], ingreso["cuenta_id"])
        self.assertEqual(reverso["movimiento_original_id"], ingreso["id"])
        self.assertEqual(reverso["motivo"], "Cobro duplicado")
        self.assertEqual(ingreso["importe"], "50.00")  # el original no cambia

        libro = (await self.libro(hoy_hotel(), hoy_hotel())).json()
        self.assertEqual((libro["total_debe"], libro["total_haber"], libro["resultado_neto"]), ("50.00", "50.00", "0.00"))

        # Los ingresos no se reversan de forma manual y un reverso no se reversa.
        manual = await self.client.post(f"{API}/movimientos/{ingreso['id']}/reverso", json={"motivo": "Manual"},
                                        headers=self.contador)
        self.assertEqual(manual.status_code, 409)
        sobre_reverso = await self.client.post(f"{API}/movimientos/{reverso['id']}/reverso", json={"motivo": "Otra vez"},
                                               headers=self.contador)
        self.assertEqual(sobre_reverso.status_code, 409)

    async def test_el_reverso_usa_la_cuenta_original_aunque_este_inactiva(self) -> None:
        factura = await self.factura_de_126_50()
        pago = (await self.pagar(factura["id"])).json()
        await self.client.put(f"{API}/cuentas-contables/{self.cuenta_ingreso}", json={
            "codigo": "ING-01", "nombre": "Cuenta ING-01", "clasificacion": "ingreso", "activo": False,
        }, headers=self.admin)
        anulacion = await self.client.post(
            f"{API}/facturas/{factura['id']}/pagos/{pago['id']}/anular",
            json={"motivo": "Error de cobro"}, headers=self.admin,
        )
        self.assertEqual(anulacion.status_code, 200, anulacion.text)
        self.assertEqual((await self.movimientos(tipo="reverso"))[0]["cuenta_id"], self.cuenta_ingreso)

    # ----- BE-09 · gastos y reversos -----

    async def test_gasto_valido_duplicado_y_reverso(self) -> None:
        gasto = await self.registrar_gasto()
        self.assertEqual(gasto.status_code, 201, gasto.text)
        self.assertEqual(gasto.json()["importe"], "35.00")
        self.assertEqual(gasto.json()["tipo"], "gasto")

        duplicado = await self.registrar_gasto()
        self.assertEqual(duplicado.status_code, 409)
        self.assertIn(f"gasto N.º {gasto.json()['id']}", duplicado.json()["detail"])
        otro_proveedor = await self.registrar_gasto(proveedor="Otro proveedor")
        self.assertEqual(otro_proveedor.status_code, 201, otro_proveedor.text)

        reverso = await self.client.post(f"{API}/movimientos/{gasto.json()['id']}/reverso",
                                         json={"motivo": "Compra devuelta"}, headers=self.contador)
        self.assertEqual(reverso.status_code, 201, reverso.text)
        self.assertEqual(reverso.json()["importe"], "-35.00")
        self.assertEqual(reverso.json()["movimiento_original_id"], gasto.json()["id"])
        self.assertEqual(reverso.json()["cuenta_id"], self.cuenta_gasto)
        segundo = await self.client.post(f"{API}/movimientos/{gasto.json()['id']}/reverso",
                                         json={"motivo": "Otra vez"}, headers=self.contador)
        self.assertEqual(segundo.status_code, 409)

        # El neto del gasto en el período es 0,00; el segundo gasto sigue en el debe.
        libro = (await self.libro(hoy_hotel(), hoy_hotel())).json()
        propios = {gasto.json()["id"], reverso.json()["id"]}
        neto_primer_gasto = sum(
            float(l["haber"]) - float(l["debe"]) for l in libro["lineas"] if l["movimiento_id"] in propios
        )
        self.assertEqual(neto_primer_gasto, 0.0)
        self.assertEqual((libro["total_debe"], libro["total_haber"], libro["resultado_neto"]), ("70.00", "35.00", "-35.00"))

    async def test_gasto_rechaza_datos_invalidos(self) -> None:
        futuro = await self.registrar_gasto(fecha="2999-01-01", comprobante="F-1")
        self.assertEqual(futuro.status_code, 422)
        self.assertIn("futura", futuro.json()["detail"])
        self.assertEqual((await self.registrar_gasto(importe="0.00", comprobante="F-2")).status_code, 422)
        self.assertEqual((await self.registrar_gasto(importe="10.999", comprobante="F-3")).status_code, 422)
        self.assertEqual((await self.registrar_gasto(comprobante="  ")).status_code, 422)
        self.assertEqual((await self.registrar_gasto(concepto="")).status_code, 422)
        self.assertEqual((await self.registrar_gasto(proveedor="Mal\x00dato", comprobante="F-4")).status_code, 422)
        cuenta_de_ingreso = await self.registrar_gasto(cuenta_id=self.cuenta_ingreso, comprobante="F-5")
        self.assertEqual(cuenta_de_ingreso.status_code, 409)
        inactiva = await self.crear_cuenta("GAS-02", "gasto", activo=False)
        self.assertEqual((await self.registrar_gasto(cuenta_id=inactiva, comprobante="F-6")).status_code, 409)
        self.assertEqual((await self.registrar_gasto(cuenta_id=9999, comprobante="F-7")).status_code, 404)
        self.assertEqual(await self.movimientos(), [])

    async def test_reversos_simultaneos_solo_se_aceptan_una_vez(self) -> None:
        gasto = (await self.registrar_gasto()).json()
        respuestas = await asyncio.gather(*(
            self.client.post(f"{API}/movimientos/{gasto['id']}/reverso", json={"motivo": f"Intento {n}"},
                            headers=self.contador)
            for n in range(4)
        ))
        self.assertEqual(sorted(r.status_code for r in respuestas), [201, 409, 409, 409])
        self.assertEqual(len(await self.movimientos(tipo="reverso")), 1)

    async def test_consultas_filtros_y_permisos_de_movimientos(self) -> None:
        gasto = (await self.registrar_gasto()).json()
        self.assertEqual((await self.client.get(f"{API}/movimientos/{gasto['id']}", headers=self.admin)).status_code, 200)
        self.assertEqual((await self.client.get(f"{API}/movimientos/9999", headers=self.contador)).status_code, 404)
        self.assertEqual(len(await self.movimientos(cuenta_id=self.cuenta_gasto)), 1)
        self.assertEqual(await self.movimientos(cuenta_id=self.cuenta_ingreso), [])
        self.assertEqual(await self.movimientos(fecha_desde="2999-01-01"), [])
        rango = await self.client.get(f"{API}/movimientos", params={
            "fecha_desde": "2026-12-31", "fecha_hasta": "2026-12-01"}, headers=self.contador)
        self.assertEqual(rango.status_code, 422)

        self.assertEqual((await self.client.get(f"{API}/movimientos")).status_code, 401)
        self.assertEqual((await self.client.get(f"{API}/movimientos", headers=self.recepcion)).status_code, 403)
        self.assertEqual((await self.registrar_gasto_como(self.recepcion)).status_code, 403)
        self.assertEqual((await self.registrar_gasto_como(self.admin)).status_code, 403)
        self.assertEqual((await self.client.post(f"{API}/movimientos/{gasto['id']}/reverso", json={"motivo": "x"},
                                                 headers=self.recepcion)).status_code, 403)
        sin_motivo = await self.client.post(f"{API}/movimientos/{gasto['id']}/reverso", json={}, headers=self.contador)
        self.assertEqual(sin_motivo.status_code, 422)

    async def registrar_gasto_como(self, cabeceras):
        return await self.client.post(f"{API}/movimientos/gastos", json={
            "fecha": hoy_hotel().isoformat(), "concepto": "Gasto", "importe": "1.00",
            "cuenta_id": self.cuenta_gasto, "proveedor": "P", "comprobante": "C-1",
        }, headers=cabeceras)

    # ----- BE-10 · libro diario -----

    async def test_libro_diario_rango_invalido_y_periodo_vacio(self) -> None:
        invertido = await self.libro(date(2026, 12, 31), date(2026, 12, 1))
        self.assertEqual(invertido.status_code, 422)
        self.assertIn("posterior", invertido.json()["detail"])

        vacio = await self.libro(date(2026, 1, 1), date(2026, 1, 31))
        self.assertEqual(vacio.status_code, 200)
        cuerpo = vacio.json()
        self.assertEqual(cuerpo["lineas"], [])
        self.assertEqual((cuerpo["total_debe"], cuerpo["total_haber"], cuerpo["resultado_neto"]), ("0.00", "0.00", "0.00"))
        self.assertEqual(cuerpo["mensaje"], "No se encontraron movimientos para el período seleccionado")

        self.assertEqual((await self.client.get(f"{API}/reportes/libro-diario",
                                                params={"fecha_inicio": "2026-12-01"}, headers=self.contador)).status_code, 422)

    async def test_libro_diario_ordena_cronologicamente_y_calcula_debe_y_haber(self) -> None:
        factura = await self.factura_de_126_50()
        await self.pagar(factura["id"], "50.00", "TX-001")
        ayer = date.fromordinal(hoy_hotel().toordinal() - 1)
        await self.registrar_gasto(fecha=ayer.isoformat(), comprobante="A-1", importe="10.00")
        await self.registrar_gasto(comprobante="A-2", importe="35.00")

        respuesta = await self.libro(ayer, hoy_hotel())
        libro = respuesta.json()
        self.assertEqual([l["fecha"] for l in libro["lineas"]], sorted(l["fecha"] for l in libro["lineas"]))
        self.assertEqual([l["referencia"] for l in libro["lineas"]], ["A-1", "TX-001", "A-2"])
        primera = libro["lineas"][0]
        self.assertEqual((primera["debe"], primera["haber"], primera["cuenta_codigo"]), ("10.00", "0.00", "GAS-01"))
        self.assertEqual(primera["usuario"], "Personal contabilidad")
        self.assertEqual((libro["total_debe"], libro["total_haber"], libro["resultado_neto"]), ("45.00", "50.00", "5.00"))
        self.assertIsNone(libro["mensaje"])

        # Fuera del rango no aparece nada del día anterior.
        solo_hoy = (await self.libro(hoy_hotel(), hoy_hotel())).json()
        self.assertEqual(len(solo_hoy["lineas"]), 2)

        self.assertEqual((await self.client.get(f"{API}/reportes/libro-diario", params={
            "fecha_inicio": "2026-12-01", "fecha_fin": "2026-12-31"}, headers=self.recepcion)).status_code, 403)
        self.assertEqual((await self.client.get(f"{API}/reportes/libro-diario", params={
            "fecha_inicio": "2026-12-01", "fecha_fin": "2026-12-31"})).status_code, 401)

    # ----- BE-10 · registro de huéspedes -----

    async def test_registro_de_huespedes_filtros_y_orden(self) -> None:
        h101 = await self.crear_habitacion("101")
        h102 = await self.crear_habitacion("102")
        h103 = await self.crear_habitacion("103")
        h104 = await self.crear_habitacion("104")
        await self.estadia_en_curso(h101, "2026-12-10", "2026-12-20", "Ana Torres")
        await self.estadia_en_curso(h102, "2026-12-12", "2026-12-14", "Beto Ruiz")
        await self.estadia_en_curso(h103, "2026-12-15", "2026-12-17", "Carla Mena")
        await self.crear_reserva(h104, "2026-12-11", "2026-12-13", "Dario Sola")  # confirmada: sin check-in

        async def consultar(**parametros):
            return await self.client.get(f"{API}/reportes/huespedes", params=parametros, headers=self.recepcion)

        todos = (await consultar()).json()
        self.assertEqual([h["nombre_completo"] for h in todos["huespedes"]], ["Carla Mena", "Beto Ruiz", "Ana Torres"])
        ana = todos["huespedes"][2]
        self.assertEqual((ana["habitacion"], ana["fecha_entrada"], ana["fecha_salida"], ana["nacionalidad"]),
                         ("101", "2026-12-10", "2026-12-20", "Ecuatoriana"))
        self.assertTrue(ana["documento"].startswith("DOC-"))

        por_habitacion = (await consultar(numero_habitacion="102")).json()
        self.assertEqual([h["nombre_completo"] for h in por_habitacion["huespedes"]], ["Beto Ruiz"])

        por_rango = (await consultar(fecha_inicio="2026-12-13", fecha_fin="2026-12-14")).json()
        self.assertEqual([h["nombre_completo"] for h in por_rango["huespedes"]], ["Beto Ruiz", "Ana Torres"])

        sin_ocupacion = (await consultar(numero_habitacion="104")).json()
        self.assertEqual(sin_ocupacion["huespedes"], [])
        self.assertEqual(sin_ocupacion["mensaje"], "No existen registros para la habitación 104 en el período seleccionado")
        self.assertEqual((await consultar(numero_habitacion="999")).status_code, 404)
        self.assertEqual((await consultar(fecha_inicio="2026-12-31", fecha_fin="2026-12-01")).status_code, 422)
        self.assertEqual((await consultar(fecha_inicio="ayer")).status_code, 422)

        self.assertEqual((await self.client.get(f"{API}/reportes/huespedes", headers=self.admin)).status_code, 200)
        self.assertEqual((await self.client.get(f"{API}/reportes/huespedes", headers=self.contador)).status_code, 403)

    # ----- BE-10 · ocupación -----

    async def test_ocupacion_30_de_50_noches_es_60_por_ciento(self) -> None:
        doble = [await self.crear_habitacion(numero, "Doble") for numero in ("101", "102", "103")]
        suite = [await self.crear_habitacion(numero, "Suite") for numero in ("104", "105")]
        await self.crear_habitacion("106", "Suite", estado="mantenimiento")  # no cuenta como disponible
        for habitacion, nombre in ((doble[0], "Ana"), (doble[1], "Beto"), (suite[0], "Carla")):
            await self.estadia_en_curso(habitacion, "2026-12-10", "2026-12-20", f"Huésped {nombre}")

        consulta = {"fecha_inicio": "2026-12-10", "fecha_fin": "2026-12-19"}
        diario = await self.client.get(f"{API}/reportes/ocupacion", params=consulta, headers=self.admin)
        self.assertEqual(diario.status_code, 200, diario.text)
        cuerpo = diario.json()
        self.assertEqual((cuerpo["noches_disponibles"], cuerpo["noches_ocupadas"], cuerpo["porcentaje"]), (50, 30, "60.00"))
        self.assertEqual(len(cuerpo["detalle_diario"]), 10)
        self.assertTrue(all(d["noches_disponibles"] == 5 and d["noches_ocupadas"] == 3 and d["porcentaje"] == "60.00"
                            for d in cuerpo["detalle_diario"]))
        self.assertIsNone(cuerpo["detalle_por_tipo"])

        por_tipo = (await self.client.get(f"{API}/reportes/ocupacion", params={**consulta, "detalle": "tipo"},
                                          headers=self.admin)).json()
        self.assertEqual([(t["tipo"], t["habitaciones"], t["noches_disponibles"], t["noches_ocupadas"], t["porcentaje"])
                          for t in por_tipo["detalle_por_tipo"]],
                         [("Doble", 3, 30, 20, "66.67"), ("Suite", 2, 20, 10, "50.00")])
        self.assertIsNone(por_tipo["detalle_diario"])

        # Un rango parcial solo cuenta las noches dentro del período; la noche de salida no se ocupa.
        parcial = (await self.client.get(f"{API}/reportes/ocupacion", params={
            "fecha_inicio": "2026-12-19", "fecha_fin": "2026-12-20"}, headers=self.admin)).json()
        self.assertEqual((parcial["noches_disponibles"], parcial["noches_ocupadas"], parcial["porcentaje"]), (10, 3, "30.00"))

    async def test_ocupacion_validaciones_y_permisos(self) -> None:
        consulta = {"fecha_inicio": "2026-12-10", "fecha_fin": "2026-12-12"}
        sin_habitaciones = await self.client.get(f"{API}/reportes/ocupacion", params=consulta, headers=self.admin)
        self.assertEqual(sin_habitaciones.status_code, 409)
        self.assertIn("Configuración incompleta", sin_habitaciones.json()["detail"])

        await self.crear_habitacion("101")
        invertido = await self.client.get(f"{API}/reportes/ocupacion", params={
            "fecha_inicio": "2026-12-12", "fecha_fin": "2026-12-10"}, headers=self.admin)
        self.assertEqual(invertido.status_code, 422)
        demasiado = await self.client.get(f"{API}/reportes/ocupacion", params={
            "fecha_inicio": "2026-01-01", "fecha_fin": "2027-12-31"}, headers=self.admin)
        self.assertEqual(demasiado.status_code, 422)
        detalle = await self.client.get(f"{API}/reportes/ocupacion", params={**consulta, "detalle": "mensual"},
                                        headers=self.admin)
        self.assertEqual(detalle.status_code, 422)

        vacia = (await self.client.get(f"{API}/reportes/ocupacion", params=consulta, headers=self.admin)).json()
        self.assertEqual((vacia["noches_disponibles"], vacia["noches_ocupadas"], vacia["porcentaje"]), (3, 0, "0.00"))
        for perfil in (self.recepcion, self.contador):
            self.assertEqual((await self.client.get(f"{API}/reportes/ocupacion", params=consulta,
                                                    headers=perfil)).status_code, 403)
        self.assertEqual((await self.client.get(f"{API}/reportes/ocupacion", params=consulta)).status_code, 401)

    async def test_integracion_factura_con_lineas_y_estados_de_pago(self) -> None:
        habitacion = await self.crear_habitacion("101", tarifa="50.00")
        reserva = await self.crear_reserva(habitacion, "2026-12-10", "2026-12-12", "Huésped de prueba")
        base = f"{API}/reservas/{reserva['id']}"
        datos = {"lineas_adicionales": [{"concepto": "Desayuno", "cantidad": 1, "precio_unitario": "10.00"}]}
        calculo = await self.client.post(f"{base}/factura/calcular", json=datos, headers=self.recepcion)
        self.assertEqual(calculo.status_code, 200, calculo.text)
        self.assertEqual(calculo.json()["total"], "126.50")
        self.assertEqual((await self.client.get(f"{API}/facturas", headers=self.contador)).json(), [])
        invalida = await self.client.post(f"{base}/factura", json={
            "lineas_adicionales": [{"concepto": "Desayuno", "cantidad": 0, "precio_unitario": "10.00"}],
        }, headers=self.recepcion)
        self.assertEqual(invalida.status_code, 422)
        self.assertEqual(invalida.json()["detail"][0]["loc"], ["body", "lineas_adicionales", 0, "cantidad"])
        self.assertIn("mayor que 0", invalida.json()["detail"][0]["msg"])
        for fecha, accion in ((date(2026, 12, 10), "check-in"), (date(2026, 12, 12), "check-out")):
            with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=fecha):
                paso = await self.client.post(f"{base}/{accion}", headers=self.recepcion)
            self.assertEqual(paso.status_code, 200, paso.text)
        factura = await self.client.post(f"{base}/factura", json=datos, headers=self.recepcion)
        self.assertEqual(factura.status_code, 201, factura.text)
        cuerpo = factura.json()
        self.assertEqual((cuerpo["subtotal"], cuerpo["impuesto"], cuerpo["estado_pago"]), ("110.00", "16.50", "pendiente"))
        self.assertEqual([linea["subtotal"] for linea in cuerpo["lineas"]], ["100.00", "10.00"])
        self.assertEqual(cuerpo["numero"], "FAC-000001")
        self.assertEqual((await self.client.post(f"{base}/factura", headers=self.recepcion)).status_code, 409)
        id_factura = cuerpo["id"]
        importe_cero = await self.pagar(id_factura, "0.00")
        self.assertEqual(importe_cero.status_code, 422)
        self.assertIn("126.50", importe_cero.json()["detail"])
        for importe, referencia, saldo, estado in (
            ("50.00", "TX-01", "76.50", "parcial"), ("76.50", "TX-02", "0.00", "pagada"),
        ):
            pago = await self.pagar(id_factura, importe, referencia)
            self.assertEqual(pago.status_code, 201, pago.text)
            listado = await self.client.get(f"{API}/facturas", headers=self.contador)
            self.assertEqual((listado.json()[0]["saldo"], listado.json()[0]["estado_pago"]), (saldo, estado))

        ruta = f"{API}/facturas/{id_factura}/pagos/{pago.json()['id']}/anular"
        motivo = {"motivo": "Corrección del pago"}
        self.assertEqual((await self.client.post(ruta, json=motivo, headers=self.contador)).status_code, 403)
        self.assertEqual((await self.client.post(ruta, json=motivo, headers=self.admin)).status_code, 200)
        listado = await self.client.get(f"{API}/facturas", headers=self.recepcion)
        self.assertEqual((listado.json()[0]["saldo"], listado.json()[0]["estado_pago"]), ("76.50", "parcial"))
        historial = await self.client.get(f"{API}/clientes/1/historial", headers=self.recepcion)
        fila = historial.json()["reservas"][0]
        self.assertEqual((fila["habitacion"], fila["estado_facturacion"], fila["fecha_check_out"]),
                         ("101", "emitida", "2026-12-12"))
        libro = (await self.libro(hoy_hotel(), hoy_hotel())).json()
        self.assertEqual((libro["total_debe"], libro["total_haber"], libro["resultado_neto"]),
                         ("76.50", "126.50", "50.00"))

    async def test_pagos_simultaneos_con_la_misma_referencia(self) -> None:
        primera = await self.factura_de_126_50()
        habitacion = await self.crear_habitacion("102")
        reserva = await self.crear_reserva(habitacion, "2026-12-10", "2026-12-12")
        segunda = await self.client.post(f"{API}/reservas/{reserva['id']}/factura", headers=self.recepcion)
        self.assertEqual(segunda.status_code, 201, segunda.text)
        respuestas = await asyncio.gather(self.pagar(primera["id"]), self.pagar(segunda.json()["id"]))
        self.assertEqual(sorted(respuesta.status_code for respuesta in respuestas), [201, 409])
        self.assertEqual(len(await self.movimientos(tipo="ingreso")), 1)

    async def test_ocupacion_aplica_los_cambios_de_estado_por_noche(self) -> None:
        habitacion = await self.crear_habitacion("101")
        await self.crear_habitacion("102")
        with patch("app.habitaciones.service.fecha_actual_en_zona", return_value=date(2026, 12, 11)):
            cambio = await self.client.patch(f"{API}/habitaciones/{habitacion}/estado",
                                             json={"estado_operativo": "mantenimiento"}, headers=self.admin)
        self.assertEqual(cambio.status_code, 200, cambio.text)
        consulta = {"fecha_inicio": "2026-12-10", "fecha_fin": "2026-12-12"}
        respuesta = await self.client.get(f"{API}/reportes/ocupacion", params=consulta, headers=self.admin)
        self.assertEqual(respuesta.status_code, 200, respuesta.text)
        self.assertEqual([fila["noches_disponibles"] for fila in respuesta.json()["detalle_diario"]], [2, 1, 1])


if __name__ == "__main__":
    unittest.main()
