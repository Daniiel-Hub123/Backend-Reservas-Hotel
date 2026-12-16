import os
from sqlite3 import Connection

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase

DEFAULT_DATABASE_URL = "sqlite:///reservas_hotel.sqlite3"


class Base(DeclarativeBase):
    pass


def get_database_url() -> str:
    return os.getenv("DATABASE_URL") or DEFAULT_DATABASE_URL


def create_database_engine(url: str) -> Engine:
    if make_url(url).get_backend_name() == "sqlite":
        engine = create_engine(url)
        event.listen(engine, "connect", enable_sqlite_foreign_keys)
        return engine

    return create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})


def enable_sqlite_foreign_keys(connection: Connection, _: object) -> None:
    connection.execute("PRAGMA foreign_keys = ON").close()
