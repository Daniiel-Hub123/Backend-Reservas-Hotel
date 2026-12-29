# Backend de reservas de hotel

Tareas T02.03 y T02.04 · Ingeniería de Software · Grupo 7

API interna para un hotel con FastAPI y PostgreSQL. Incluye acceso y configuración, habitaciones y reservas, clientes y huéspedes, facturación y pagos, movimientos y reportes. El cierre de BE-11 documenta la integración y sus resultados.

## Documentos del proyecto

- [SRS T02.01 · Especificación de requerimientos (PDF)](docs/referencias/T02_01_Grupo7.pdf)
- [SDD T02.02 · Descripción del diseño (PDF)](docs/referencias/T02_02_Grupo7_BarrosDaniel.pdf)
- [T02.03 · Consigna y plantilla de la tarea (Word)](docs/referencias/T02_03_GrupoXX_Apellido1Nombre1.docx)
- [Plan de trabajo por integrante](docs/plan.md)
- [Acuerdos de diseño e integración](docs/diseno.md)
- [Avances del backend, pruebas y registros de IA](docs/avances_backend/)
- [Verificación final de BE-11](docs/avances_backend/daniel-barros-integracion-final.md)
- [Guía de entrega común](docs/entrega.md)
- [T02.04 · Guía de pruebas unitarias y cobertura](docs/Guia_Pruebas_Unitarias.md)
- [T02.04 · Informe de pruebas unitarias y cobertura (PDF)](docs/referencias/T02_04_Grupo7_BarrosDaniel.pdf)

## Arranque en Windows

### 1. Clona el repositorio

Ten instalados **Git**, **Python 3.14** y **PostgreSQL**. Para crear la base, esta guía usa **pgAdmin**. Abre PowerShell y ejecuta lo siguiente.

```powershell
git clone https://github.com/Daniiel-Hub123/Backend-Reservas-Hotel.git reservas-hotel
cd reservas-hotel
python --version
```

Si `python --version` muestra otra versión y ya instalaste Python 3.14, crea el entorno desde esta carpeta con `py -3.14 -m venv .venv`. Si ya tienes el repositorio clonado, actualiza `main` con `git pull --ff-only`.

### 2. Crea una base vacía en pgAdmin

1. Abre pgAdmin y conéctate a tu servidor PostgreSQL local.
2. En el panel izquierdo, haz clic derecho en **Databases → Create → Database**.
3. Escribe `reservas_hotel` en **Database**. En **Owner**, elige la cuenta con la que te conectarás desde PowerShell, por ejemplo `postgres`. Pulsa **Save**.

Cada integrante crea su propia base local. El script de arranque creará las tablas y cargará los perfiles iniciales mediante Alembic.

### 3. Conecta PostgreSQL y arranca FastAPI

En PowerShell, desde la raíz del repositorio, cambia `postgres` si elegiste otro propietario. Introduce la contraseña del usuario de **PostgreSQL** cuando PowerShell la pida. El ejemplo usa el puerto local `5432`.

```powershell
$credencialPg = Get-Credential -UserName 'postgres' -Message 'Contraseña de PostgreSQL'
$usuarioPgUrl = [uri]::EscapeDataString($credencialPg.UserName)
$clavePgUrl = [uri]::EscapeDataString($credencialPg.GetNetworkCredential().Password)
$env:DATABASE_URL = "postgresql+psycopg://${usuarioPgUrl}:${clavePgUrl}@127.0.0.1:5432/reservas_hotel"
Remove-Variable credencialPg, usuarioPgUrl, clavePgUrl
.\iniciar.cmd
```

`iniciar.cmd` prepara `.venv`, instala las dependencias, aplica las migraciones pendientes y arranca la API. Con el cierre de BE-11, la revisión de Alembic es `0009`. Mantén esa terminal abierta. La primera instalación requiere Internet. Si cierras la terminal, vuelve a definir `DATABASE_URL` al arrancar.

Abre [Swagger](http://127.0.0.1:8000/docs) y ejecuta `GET /salud/base-de-datos` con **Try it out → Execute**. El resultado esperado es `200` con `{"estado":"disponible"}`.

### 4. Crea tu administrador e inicia sesión

En una base recién creada, detén el servidor con **Ctrl+C** y ejecuta lo siguiente desde la **misma terminal**. El comando te pide un nombre completo, un nombre de usuario y una contraseña para entrar a la aplicación.

```powershell
.\.venv\Scripts\python.exe -m app.configuracion.crear_admin
.\iniciar.cmd
```

1. Abre Swagger y ejecuta `POST /api/v1/auth/login`. Usa los campos `nombre_usuario` y `contrasena` con la cuenta de la aplicación que acabas de crear.
2. Copia el campo `token` de la respuesta y pega su valor en **Authorize**. Swagger añadirá el prefijo `Bearer`.
3. Ejecuta `GET /api/v1/auth/me`. Debe devolver `200` con `perfil_codigo` igual a `administrador`.

La contraseña que usaste en el paso 3 conecta FastAPI a PostgreSQL. La que elegiste en el paso 4 te permite entrar a la API.

### Si algo falla

| Lo que ves | Qué revisar |
| --- | --- |
| PowerShell no reconoce `python`. | Instala Python 3.14 o comprueba que el comando está disponible en una terminal nueva. |
| El script pide `DATABASE_URL`. | Repite el paso 3 en la terminal desde la cual arrancas la API. |
| Alembic indica un error de conexión. | Comprueba que PostgreSQL esté activo y que coincidan el puerto, el nombre `reservas_hotel` y la cuenta propietaria. Prueba esas credenciales en pgAdmin. |
| Swagger responde `401` en una ruta protegida. | Inicia sesión otra vez y actualiza el token en **Authorize**. |
| Swagger responde `403` y el token funciona. | Inicia sesión con el perfil requerido por la operación. |
| La API responde `503` al consultar la base de datos. | Comprueba que el servidor PostgreSQL siga activo y reinicia FastAPI si cambiaste la URL de conexión. |

## Probar el recorrido completo en Swagger

1. **Administrador.** Crea un usuario de recepción y uno de contabilidad. Crea la cuenta contable de ingreso, guarda los parámetros del hotel y registra una habitación habilitada a 50,00 por noche. [Datos de ejemplo](#datos-de-ejemplo-para-swagger)
2. **Recepción.** Cambia el token en **Authorize**. Consulta la disponibilidad, crea al cliente titular y registra una reserva de dos noches. Vincula un huésped y registra el check-in. [Ejemplos de operación](#habitaciones-clientes-y-estadías)
3. **Recepción.** Calcula la factura con un servicio adicional de 10,00, emítela y registra un pago de 50,00. Con el impuesto del ejemplo, el total es 126,50 y el saldo 76,50. Registra el check-out. En `GET /api/v1/clientes/{cliente_id}/historial` verás la habitación, la reserva finalizada y el estado de facturación `emitida`.
4. **Contabilidad.** Consulta `GET /api/v1/movimientos?tipo=ingreso` y el libro diario de la fecha del cobro. Debe aparecer un solo ingreso de 50,00. Consulta el registro de huéspedes con el token de recepción o administrador y el reporte de ocupación con el de administrador.
5. **Administrador.** Anula el pago con un motivo. El saldo vuelve a 126,50. Contabilidad puede consultar el ingreso original y su reverso. Si el período solo contiene estas dos operaciones, el libro diario queda con neto de 0,00.

Los IDs de los ejemplos se reemplazan por los que devuelve tu base. Consulta los [resultados y casos de rechazo de BE-11](docs/avances_backend/daniel-barros-integracion-final.md).

## Datos de ejemplo para Swagger

Usa el token del perfil indicado para cada operación.

### Usuarios · BE-01

En `POST /api/v1/usuarios`, envía un usuario de prueba. Un alta válida devuelve `201` y repetir el nombre de usuario devuelve `409`.

```json
{
  "nombre_completo": "Recepcionista de prueba",
  "nombre_usuario": "recepcion.demo",
  "contrasena": "DemoRecepcion2026",
  "perfil_codigo": "recepcionista",
  "activo": true
}
```

Para contabilidad, usa otro `nombre_usuario` y cambia `perfil_codigo` a `contabilidad`.

### Cuentas y parámetros · BE-02

Ejecuta `POST /api/v1/cuentas-contables` y guarda el `id` que devuelve.

```json
{
  "codigo": "ING-01",
  "nombre": "Ingresos por hospedaje",
  "clasificacion": "ingreso",
  "activo": true
}
```

Ejecuta `PUT /api/v1/parametros-hotel` reemplazando `1` por el `id` de la cuenta de ingreso. El impuesto del ejemplo es un dato de prueba.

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

Consulta `GET /api/v1/parametros-hotel`. Si reenvías el `PUT` con la hora `25:00`, debe responder `422` y conservar los valores guardados. [Resultados de las pruebas de BE-01 y BE-02](docs/avances_backend/daniel-barros.md)

### Habitaciones, clientes y estadías

Con el token de **administrador**, ejecuta `POST /api/v1/habitaciones` y guarda el `id`.

```json
{"numero":"101","tipo":"Doble","capacidad_maxima":2,"tarifa_noche":"50.00","estado_operativo":"habilitada"}
```

Con el token de **recepción**, ejecuta `GET /api/v1/habitaciones/disponibilidad` con `fecha_entrada` y `fecha_salida`. Para probar todo en una sesión, usa la fecha actual del hotel como entrada y suma dos días para la salida. El formato es `AAAA-MM-DD`.

En `POST /api/v1/clientes`, crea al titular.

```json
{"tipo_documento":"CEDULA","numero_documento":"1111111111","nombre_completo":"Cliente de prueba","telefono":"070000002"}
```

En `POST /api/v1/reservas`, usa `cliente_titular_id`, `habitacion_id`, `fecha_entrada` y `fecha_salida`. Con el ID de la reserva, registra el huésped en `POST /api/v1/huespedes`. Ajusta los IDs antes de enviar.

```json
{"reserva_id":1,"cliente_id":1,"nombre_completo":"Cliente de prueba","documento":"1111111111","nacionalidad":"Ecuatoriana","es_titular":true}
```

Ejecuta `POST /api/v1/reservas/{reserva_id}/check-in` y deja el `check-out` para el final del recorrido. El reporte de ocupación usa noches y fechas efectivas. Si registras entrada y salida el mismo día durante la demostración, la estadía quedará finalizada sin noches efectivas.

### Facturas y pagos · BE-07 y BE-08

Con el perfil **recepcionista**, usa `POST /api/v1/reservas/{id}/factura/calcular` para revisar los totales y `POST /api/v1/reservas/{id}/factura` para emitir. Ambas rutas añaden la línea de hospedaje. Puedes enviar este cuerpo para añadir servicios.

```json
{
  "lineas_adicionales": [
    {"concepto": "Desayuno", "cantidad": 1, "precio_unitario": "10.00"}
  ]
}
```

Con dos noches a 50,00 y el impuesto de prueba de 15 %, obtendrás un total de 126,50. En `POST /api/v1/facturas/{id}/pagos`, usa `{"forma_pago":"tarjeta","referencia":"TX-001","importe":"50.00"}`. Guarda el ID del pago. En `GET /api/v1/facturas`, el saldo debe quedar en 76,50 y el estado de pago en `parcial`. Para anularlo, usa el token de **administrador** en `POST /api/v1/facturas/{factura_id}/pagos/{pago_id}/anular` y envía `{"motivo":"Corrección del cobro"}`.

### Movimientos y reportes · BE-09 y BE-10

Cada pago crea su ingreso. Consúltalo con `GET /api/v1/movimientos?tipo=ingreso`. Para los gastos, crea antes una cuenta de clasificación `gasto` y usa su `id` en `POST /api/v1/movimientos/gastos`. Con el perfil `contabilidad`, un alta válida devuelve `201` y repetir el proveedor y el comprobante devuelve `409`.

```json
{
  "fecha": "2026-12-21",
  "concepto": "Compra de artículos de limpieza",
  "importe": "35.00",
  "cuenta_id": 2,
  "proveedor": "Limpieza SA",
  "comprobante": "001-001-000123"
}
```

Sustituye `fecha` por la fecha del hotel y `cuenta_id` por el ID de la cuenta de gasto. Corrige un gasto con `POST /api/v1/movimientos/{id}/reverso` y el cuerpo `{"motivo": "Compra devuelta"}`. El ingreso se reversa al anular su pago. Usa los reportes con las fechas de tus datos.

- `GET /api/v1/reportes/libro-diario` con `fecha_inicio` y `fecha_fin`. Contabilidad o administrador pueden consultar debe, haber, totales y resultado neto.
- `GET /api/v1/reportes/huespedes` con filtro opcional `numero_habitacion`. Recepción o administrador pueden consultar huéspedes de estadías en curso o finalizadas.
- `GET /api/v1/reportes/ocupacion` con `fecha_inicio`, `fecha_fin` y `detalle` igual a `diario` o `tipo`. Disponible para administrador. [Pruebas de BE-09 y BE-10](docs/avances_backend/matias-sinchi.md)

## Pruebas automatizadas

### Pruebas unitarias y cobertura · T02.04 (sin PostgreSQL)

Las pruebas unitarias aisladas en `tests/unit/` utilizan `unittest` y `unittest.mock`, por lo que se ejecutan sin requerir PostgreSQL. La cobertura se mide con `Coverage.py` y se verifica el umbral mínimo del **60 % en métodos** mediante `scripts/cobertura_metodos.py`. Consulta la [guía del equipo para T02.04](docs/Guia_Pruebas_Unitarias.md).

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m coverage run -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m coverage report
.\.venv\Scripts\python.exe -m coverage html
.\.venv\Scripts\python.exe -m coverage json -o coverage.json
.\.venv\Scripts\python.exe scripts\cobertura_metodos.py --json coverage.json --minimo 60
```

Sin `HOTEL_TEST_DATABASE_URL`, las 35 pruebas de integración contra PostgreSQL se omiten (`skipped`) y se ejecutan todas las pruebas unitarias e independientes de base de datos. El reporte visual de `Coverage.py` se genera en `htmlcov\index.html`.

**Resultado verificado de cierre T02.04 (sin PostgreSQL, 5 integrantes en `main`):** `99` pruebas descubiertas (`64` aprobadas, `0` fallos, `35` de integración omitidas), **161/199 métodos cubiertos (`80,90 %`)** y **`92,42 %`** en `Coverage.py` (`1626/1745` sentencias, `288/326` ramas). Ver el [informe completo T02.04 (PDF)](docs/referencias/T02_04_Grupo7_BarrosDaniel.pdf).

### Pruebas de integración · PostgreSQL

Con `DATABASE_URL` definida para tu **base local de pruebas**, ejecuta estos comandos en PowerShell. El usuario de PostgreSQL debe tener permiso para crear esquemas. Las pruebas de integración crean y retiran sus propios esquemas.

```powershell
$env:HOTEL_TEST_DATABASE_URL = $env:DATABASE_URL
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m alembic current
.\.venv\Scripts\python.exe -m alembic check
```

## Respaldo y recuperación · BE-11

Usa los comandos de PostgreSQL de la misma versión principal que el servidor. Agrega la carpeta que contiene `pg_dump` y `pg_restore` al `PATH` de la cuenta encargada del respaldo. Con `DATABASE_URL` configurada para la base de origen, ejecuta desde la raíz del repositorio.

```powershell
.\.venv\Scripts\python.exe .\scripts\respaldo.py crear 'C:\Respaldos\ReservasHotel'
```

En el Programador de tareas de Windows, crea una tarea con dos desencadenadores diarios, por ejemplo a las 00:00 y 12:00. En la acción, usa la ruta absoluta del Python de `.venv` como programa, `scripts\respaldo.py crear "C:\Respaldos\ReservasHotel"` como argumentos y la carpeta del repositorio en **Iniciar en**. La cuenta de la tarea debe tener `DATABASE_URL` y poder escribir en la carpeta de copias. Ejecuta la tarea una vez y comprueba que generó un archivo `.dump`.

Para verificar la recuperación, crea una base vacía llamada `reservas_recuperacion`. Mantén `DATABASE_URL` apuntando a la base original y selecciona una copia de las últimas 24 horas. Usa la ruta que imprimió el comando de creación.

```powershell
.\.venv\Scripts\python.exe .\scripts\respaldo.py restaurar 'C:\Respaldos\ReservasHotel\hotel-fecha-UTC.dump' reservas_recuperacion
```

Después conecta la API a `reservas_recuperacion` y verifica una reserva, su factura y el libro diario. Consulta el [registro de pruebas y cierre de BE-11](docs/avances_backend/daniel-barros-integracion-final.md).

## Arranque en macOS o Linux

Crea la base de PostgreSQL del mismo modo. Desde la raíz del repositorio, con Python 3.14, define `DATABASE_URL` con tu usuario y contraseña de PostgreSQL. Codifica los caracteres reservados de la contraseña como en el paso 3.

```bash
export DATABASE_URL='postgresql+psycopg://postgres:TU_CLAVE@127.0.0.1:5432/reservas_hotel'
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m app.configuracion.crear_admin
python -m uvicorn app.main:app --reload
```

Ejecuta `crear_admin` una sola vez por base local.
