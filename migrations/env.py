from alembic import context

from app.database import Base, create_database_engine, get_database_url


def run_migrations() -> None:
    database_url = get_database_url()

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
