# Backend de reservas de hotel

Tarea T02.03 · Ingeniería de Software · Grupo 7

API interna para recepción, administración y contabilidad de un hotel. El repositorio usa FastAPI, PostgreSQL, SQLAlchemy y Alembic. El módulo de Configuración incluye acceso, usuarios, cuentas contables y parámetros del hotel. El trabajo de los demás módulos se distribuye en el [plan](docs/plan.md).

## Documentos del proyecto

- [SRS T02.01 · Especificación de requerimientos (PDF)](docs/referencias/T02_01_Grupo7.pdf)
- [SDD T02.02 · Descripción del diseño (PDF)](docs/referencias/T02_02_Grupo7_BarrosDaniel.pdf)
- [Avances por integrante](docs/avances/)

## Arranque local con PostgreSQL

Instala Python 3.14 y PostgreSQL. En pgAdmin, crea un rol de acceso para la aplicación y una base vacía llamada `reservas_hotel` con ese rol como propietario. En PowerShell, desde el repositorio, define tu URL y arranca la API.

```powershell
$env:DATABASE_URL = 'postgresql+psycopg://hotel_app:TU_CLAVE@127.0.0.1:5432/reservas_hotel'
.\iniciar.cmd
```

Reemplaza `TU_CLAVE` por tu contraseña local y codifica los caracteres reservados de la URL. Mantén la variable en la terminal. El script prepara el entorno, instala las dependencias, aplica las migraciones y arranca FastAPI. Alembic crea las tablas y los tres perfiles iniciales.

En macOS o Linux, define `DATABASE_URL` con `export` y ejecuta estos comandos desde la raíz.

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

Abre [Swagger en el puerto 8000](http://127.0.0.1:8000/docs). Ejecuta `GET /salud/base-de-datos` para verificar la conexión. El estado esperado con PostgreSQL disponible es `200`.

## Probar el módulo de usuarios

Después de aplicar las migraciones, detén la API con Ctrl+C y crea el primer administrador desde la misma terminal. Escribe su contraseña cuando el programa la pida.

```powershell
.\.venv\Scripts\python.exe -m app.configuracion.crear_admin
.\iniciar.cmd
```

1. En Swagger, ejecuta `POST /api/v1/auth/login` con `nombre_usuario` y `contrasena` del administrador.
2. Copia el campo `token` de la respuesta y pégalo en **Authorize**. Ejecuta `GET /api/v1/perfiles` para consultar los códigos disponibles.
3. Prueba `POST /api/v1/usuarios` con `nombre_completo`, `nombre_usuario`, `contrasena`, `perfil_codigo` y `activo`. Espera `201` con datos válidos y `409` si repites el nombre de usuario.

El recorrido de ese ejemplo es **controlador → servicio → repositorio → PostgreSQL**. `schema.py` contiene los datos de entrada y salida, como los DTO en Spring Boot. El controlador recibe la petición, el servicio aplica las reglas y el repositorio consulta con SQLAlchemy.

## Probar las cuentas y los parámetros

Usa la sesión del administrador en Swagger. Crea primero una cuenta de ingreso con `POST /api/v1/cuentas-contables`.

```json
{
  "codigo": "ING-01",
  "nombre": "Ingresos por hospedaje",
  "clasificacion": "ingreso",
  "activo": true
}
```

La respuesta devuelve el `id` de la cuenta. Úsalo como `cuenta_hospedaje_id` en `PUT /api/v1/parametros-hotel`.

```json
{
  "nombre_comercial": "Hotel de prueba",
  "direccion": "Dirección de prueba",
  "telefono": "070000000",
  "moneda": "USD",
  "zona_horaria": "America/Guayaquil",
  "hora_entrada": "14:00",
  "hora_salida": "11:00",
  "impuesto": "15.00",
  "cuenta_hospedaje_id": 1
}
```

Sustituye el `1` por el ID que recibiste. Consulta lo guardado con `GET /api/v1/parametros-hotel`. Para ver la validación, envía otra vez el mismo cuerpo con `hora_entrada` igual a `25:00`. La API devuelve `422` y conserva los valores anteriores. El catálogo inicial admite USD y EUR. El 15 % es solo un valor para el ejemplo.

## Trabajar en equipo

1. Toma la tarea que corresponde a tu módulo en el [plan](docs/plan.md).
2. Abre una rama desde `main` con su ID. Por ejemplo, `git switch -c feature/be-03-habitaciones`.
3. Usa los [acuerdos de diseño](docs/diseno.md) para nombrar rutas, mantener las capas y coordinar transacciones.
4. Compara los criterios de aceptación con la SRS, comprueba la documentación OpenAPI y vincula la tarea con la contribución de código.
5. Guarda tus avances, pruebas y usos de IA en tu archivo de la [carpeta de avances](docs/avances/). Consulta la [guía de entrega común](docs/entrega.md).

Ejecuta las pruebas iniciales con estas dependencias de desarrollo.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
```

Para incluir las pruebas de acceso, define `HOTEL_TEST_DATABASE_URL` con la URL de una base de pruebas de PostgreSQL. El rol necesita permiso para crear esquemas temporales en esa base.
