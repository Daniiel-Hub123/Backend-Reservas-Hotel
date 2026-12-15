# Backend de reservas de hotel

Tarea T02.03 · Ingeniería de Software · Grupo 7

API interna para recepción, administración y contabilidad de un hotel. El repositorio arranca con FastAPI, PostgreSQL, SQLAlchemy y Alembic. La base inicial publica Swagger y comprueba el estado de la API y la conexión a datos. La implementación de los módulos del hotel se distribuye en el [plan de trabajo](docs/plan.md).

## Documentos del proyecto

- [SRS T02.01 · Especificación de requerimientos (PDF)](docs/referencias/T02_01_Grupo7.pdf)
- [SDD T02.02 · Descripción del diseño (PDF)](docs/referencias/T02_02_Grupo7_BarrosDaniel.pdf)

## Ejecutar en Windows

Ejecuta estos comandos en PowerShell desde la raíz del repositorio con Python 3.14.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Abre [Swagger en el puerto 8000](http://127.0.0.1:8000/docs). La especificación se sirve en [openapi.json](http://127.0.0.1:8000/openapi.json).

| Ruta | Resultado |
| --- | --- |
| `GET /salud` | Devuelve `200` cuando la API está activa. |
| `GET /salud/base-de-datos` | Devuelve `200` cuando PostgreSQL responde. Devuelve `503` si falta la configuración o falla la conexión. |

Para probar con PostgreSQL, crea una base de desarrollo y un usuario con permisos sobre esa base. Define la URL con tus credenciales locales y reinicia la API desde la misma terminal. Codifica los caracteres reservados de la contraseña para usarlos en una URL.

```powershell
$env:DATABASE_URL = 'postgresql+psycopg://usuario:contrasena@127.0.0.1:5432/reservas_hotel'
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

Alembic queda configurado. Las tablas de negocio se agregan mediante las migraciones de cada tarea, en el orden del plan.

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
