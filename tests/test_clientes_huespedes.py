import unittest
from fastapi.testclient import TestClient
from app.main import app


class TestClientesHuespedes(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_ruta_clientes_existe(self):
        res = self.client.get("/api/v1/clientes")
        self.assertIn(res.status_code, (200, 401))


if __name__ == "__main__":
    unittest.main()