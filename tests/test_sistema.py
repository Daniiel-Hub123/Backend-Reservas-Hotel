import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import OperationalError

from app.main import create_app


class SystemRoutesTest(unittest.IsolatedAsyncioTestCase):
    async def test_serves_swagger_with_the_database_error_documented(self) -> None:
        api = create_app()
        async with AsyncClient(transport=ASGITransport(app=api), base_url="http://test") as client:
            self.assertEqual((await client.get("/docs")).status_code, 200)
            schema = (await client.get("/openapi.json")).json()
            responses = schema["paths"]["/salud/base-de-datos"]["get"]["responses"]
            self.assertIn("200", responses)
            self.assertIn("503", responses)

    async def test_api_creates_local_sqlite_file_without_database_url(self) -> None:
        with TemporaryDirectory() as location:
            database_file = Path(location) / "reservas_hotel.sqlite3"
            url = f"sqlite:///{database_file.as_posix()}"
            with patch.dict(os.environ, DATABASE_URL=""), patch("app.database.DEFAULT_DATABASE_URL", url):
                api = create_app()
                async with api.router.lifespan_context(api):
                    async with AsyncClient(transport=ASGITransport(app=api), base_url="http://test") as client:
                        status = await client.get("/salud")
                        self.assertEqual(status.status_code, 200)
                        database_status = await client.get("/salud/base-de-datos")
                        self.assertEqual(database_status.status_code, 200)
                        self.assertEqual(database_status.json(), {"estado": "disponible"})

            self.assertTrue(database_file.is_file())

    async def test_database_error_returns_a_generic_503(self) -> None:
        api = create_app("postgresql+psycopg://usuario@localhost/hotel")
        error = OperationalError("SELECT 1", {}, OSError("Detalle interno"))
        with patch("sqlalchemy.engine.Engine.connect", side_effect=error):
            async with AsyncClient(transport=ASGITransport(app=api), base_url="http://test") as client:
                await self.assert_database_unavailable(client)

    async def assert_database_unavailable(self, client: AsyncClient) -> None:
        response = await client.get("/salud/base-de-datos")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"estado": "no_disponible"})
