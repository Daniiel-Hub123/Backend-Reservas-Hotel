from getpass import getpass

from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.configuracion.model import ADMINISTRADOR
from app.configuracion.schema import UsuarioNuevo
from app.configuracion.service import Conflicto, RecursoInexistente, crear_administrador_inicial
from app.database import create_database_engine, get_database_url


def main() -> None:
    url = get_database_url()
    if url is None:
        raise SystemExit("Define DATABASE_URL antes de crear el administrador.")

    nombre = input("Nombre completo: ")
    usuario = input("Nombre de usuario: ")
    contrasena = getpass("Contraseña (al menos 8 caracteres): ")
    if getpass("Repite la contraseña: ") != contrasena:
        raise SystemExit("Las contraseñas deben coincidir.")
    try:
        datos = UsuarioNuevo(
            nombre_completo=nombre, nombre_usuario=usuario, contrasena=contrasena,
            perfil_codigo=ADMINISTRADOR, activo=True,
        )
    except ValidationError:
        raise SystemExit("Revisa el nombre, el usuario y la longitud de la contraseña.") from None

    engine = create_database_engine(url)
    try:
        with Session(engine) as db:
            cuenta = crear_administrador_inicial(db, datos)
            print(f"Administrador creado: {cuenta.nombre_usuario}.")
    except (Conflicto, RecursoInexistente) as error:
        raise SystemExit(str(error)) from None
    except SQLAlchemyError:
        raise SystemExit("Comprueba la conexión y ejecuta las migraciones antes de crear la cuenta.") from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
