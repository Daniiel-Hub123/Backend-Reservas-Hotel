import unittest

from app.main import create_app


class TestClientesHuespedes(unittest.TestCase):
    def test_las_rutas_se_documentan_con_autenticacion(self):
        rutas = create_app().openapi()["paths"]
        for ruta, metodo in (
            ("/api/v1/clientes", "get"),
            ("/api/v1/clientes", "post"),
            ("/api/v1/clientes/{cliente_id}/historial", "get"),
            ("/api/v1/huespedes", "post"),
            ("/api/v1/huespedes/reserva/{reserva_id}", "get"),
        ):
            self.assertEqual(rutas[ruta][metodo]["security"], [{"HTTPBearer": []}])


if __name__ == "__main__":
    unittest.main()
