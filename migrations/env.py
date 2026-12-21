from alembic import context

import app.clientes.model
import app.configuracion.model  # Registra las tablas en Base.metadata.
import app.habitaciones.model  # Registra las tablas en Base.metadata.
import app.huespedes.model
import app.movimientos.model
import app.facturacion.model
import app.reservas.model  # Registra las tablas en Base.metadata.
from app.database import Base, create_database_engine, get_database_url


def run_migrations() -> None:
    database_url = get_database_url()
    if not database_url:
        raise RuntimeError("Define DATABASE_URL antes de ejecutar las migraciones.")

    if context.is_offline_mode():
        context.configure(url=database_url, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
        return

    engine = create_database_engine(database_url)
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
