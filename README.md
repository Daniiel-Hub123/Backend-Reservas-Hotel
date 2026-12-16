# Backend de reservas de hotel

Tarea T02.03 · Ingeniería de Software · Grupo 7

API interna para recepción, administración y contabilidad de un hotel. El repositorio usa FastAPI, SQLAlchemy y Alembic. Arranca con SQLite para desarrollo local y admite PostgreSQL para las pruebas de integración. La implementación de los módulos del hotel se distribuye en el [plan de trabajo](docs/plan.md).

## Documentos del proyecto

- [SRS T02.01 · Especificación de requerimientos (PDF)](docs/referencias/T02_01_Grupo7.pdf)
- [SDD T02.02 · Descripción del diseño (PDF)](docs/referencias/T02_02_Grupo7_BarrosDaniel.pdf)

## Arranque local

En Windows, instala Python 3.14 con el comando `python` habilitado. Después de clonar el repositorio, abre PowerShell en su carpeta y ejecuta el script de arranque.

```powershell
.\iniciar.cmd
```

El script prepara el entorno de Python, instala las dependencias, aplica las migraciones y arranca FastAPI. SQLite crea el archivo local `reservas_hotel.sqlite3` automáticamente. Git ignora ese archivo para que cada integrante trabaje con sus propios datos. La primera instalación de dependencias requiere conexión a PyPI.

En macOS o Linux, con Python 3.14, ejecuta los mismos pasos desde la raíz del repositorio.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Abre [Swagger en el puerto 8000](http://127.0.0.1:8000/docs). Allí puedes ejecutar las rutas con **Try it out**. La especificación se sirve en [openapi.json](http://127.0.0.1:8000/openapi.json).

| Ruta | Resultado |
| --- | --- |
| `GET /salud` | Devuelve `200` cuando la API está activa. |
| `GET /salud/base-de-datos` | Devuelve `200` cuando responde el motor configurado. Devuelve `503` cuando falla la conexión. |

## Integración con PostgreSQL

Para verificar los escenarios de concurrencia de la SDD, usa PostgreSQL con una base de pruebas. Define `DATABASE_URL` con tus credenciales locales en la misma terminal. Codifica los caracteres reservados de la contraseña para usarlos en la URL.

```powershell
$env:DATABASE_URL = 'postgresql+psycopg://usuario:contrasena@127.0.0.1:5432/reservas_hotel'
.\iniciar.cmd
```

Para volver a SQLite en esa terminal, detén la API y ejecuta `Remove-Item Env:DATABASE_URL` antes de reiniciar. Las tablas de negocio se agregan con las migraciones de cada tarea, en el orden del plan.

## Trabajar en equipo

1. Toma la tarea que corresponde a tu módulo en el [plan](docs/plan.md).
2. Abre una rama desde `main` con su ID. Por ejemplo, `git switch -c feature/be-03-habitaciones`.
3. Usa los [acuerdos de diseño](docs/diseno.md) para nombrar rutas, mantener las capas y coordinar transacciones.
4. Compara los criterios de aceptación con la SRS, comprueba la documentación OpenAPI y vincula la tarea con la contribución de código.
5. Registra la evidencia que corresponda en la [guía de entrega e IA](docs/entrega.md).

Ejecuta las pruebas iniciales con estas dependencias de desarrollo.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
```
