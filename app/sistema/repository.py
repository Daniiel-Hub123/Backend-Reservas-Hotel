from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError


class DatabaseRepository:
    def __init__(self, engine: Engine | None) -> None:
        self.engine = engine

    def is_available(self) -> bool:
        if self.engine is None:
            return False

        try:
            with self.engine.connect() as connection:
                return connection.execute(text("SELECT 1")).scalar_one() == 1
        except DBAPIError:
            return False
