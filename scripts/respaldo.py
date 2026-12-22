"""Crea una copia PostgreSQL o recupera una copia reciente en una base aparte."""

import argparse
import os
import re
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.engine import make_url

FORMATO = "hotel-%Y%m%dT%H%M%S-%fZ.dump"


def conexion() -> dict[str, str]:
    url = make_url(os.environ["DATABASE_URL"])
    if url.get_backend_name() != "postgresql" or not url.database:
        raise ValueError("DATABASE_URL debe indicar una base de PostgreSQL.")
    variables = {
        "PGHOST": url.host, "PGPORT": str(url.port) if url.port else None,
        "PGUSER": url.username, "PGPASSWORD": url.password, "PGDATABASE": url.database,
        "PGSSLMODE": url.query.get("sslmode"),
    }
    entorno = os.environ.copy()
    # La conexión se toma de DATABASE_URL y no se pasa la contraseña en la orden.
    for variable, valor in variables.items():
        if valor is None:
            entorno.pop(variable, None)
        else:
            entorno[variable] = valor
    return entorno


def crear(directorio: Path, entorno: dict[str, str]) -> Path:
    directorio.mkdir(parents=True, exist_ok=True)
    copia = directorio / datetime.now(UTC).strftime(FORMATO)
    temporal = copia.with_suffix(".tmp")
    try:
        subprocess.run(["pg_dump", "--no-password", "--format=custom", "--file", str(temporal)],
                       env=entorno, check=True)
        temporal.replace(copia)
    finally:
        temporal.unlink(missing_ok=True)
    return copia


def restaurar(copia: Path, base_destino: str, entorno: dict[str, str]) -> None:
    if not re.fullmatch(r"[a-z_][a-z0-9_]{0,62}", base_destino) or base_destino == entorno["PGDATABASE"]:
        raise ValueError("Elige una base de recuperación vacía y distinta de la base de origen.")
    fecha = datetime.strptime(copia.name, FORMATO).replace(tzinfo=UTC)
    if not timedelta() <= datetime.now(UTC) - fecha <= timedelta(hours=24):
        raise ValueError("Elige una copia con fecha válida de las últimas 24 horas.")
    entorno = {**entorno, "PGDATABASE": base_destino}
    subprocess.run(
        ["pg_restore", "--no-password", "--dbname", base_destino, "--single-transaction",
         "--exit-on-error", "--no-owner", "--no-privileges", str(copia)],
        env=entorno, check=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    acciones = parser.add_subparsers(dest="accion", required=True)
    respaldo = acciones.add_parser("crear", help="Generar un respaldo")
    respaldo.add_argument("directorio", type=Path)
    recuperacion = acciones.add_parser("restaurar", help="Recuperar en una base vacía")
    recuperacion.add_argument("copia", type=Path)
    recuperacion.add_argument("base_destino")
    args = parser.parse_args()
    try:
        entorno = conexion()
        if args.accion == "crear":
            print(f"Copia creada: {crear(args.directorio, entorno)}")
        else:
            restaurar(args.copia, args.base_destino, entorno)
            print(f"Copia recuperada en {args.base_destino}.")
    except KeyError:
        parser.exit(1, "Define DATABASE_URL antes de ejecutar el respaldo.\n")
    except (ValueError, OSError) as error:
        parser.exit(1, f"{error}\n")
    except subprocess.CalledProcessError:
        parser.exit(1, "PostgreSQL no pudo completar la operación. Revisa el error anterior.\n")


if __name__ == "__main__":
    main()
