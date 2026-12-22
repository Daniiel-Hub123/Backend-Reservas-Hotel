# Backend de reservas de hotel

Tarea T02.03 · Ingeniería de Software · Grupo 7

API interna para un hotel con FastAPI y PostgreSQL. Están disponibles Configuración (BE-01 y BE-02), Habitaciones y Reservas (BE-03 y BE-04), Clientes y Huéspedes (BE-05 y BE-06), Facturas y Pagos (BE-07 y BE-08), y Movimientos y Reportes (BE-09 y BE-10).

## Documentos del proyecto

- [SRS T02.01 · Especificación de requerimientos (PDF)](docs/referencias/T02_01_Grupo7.pdf)
- [SDD T02.02 · Descripción del diseño (PDF)](docs/referencias/T02_02_Grupo7_BarrosDaniel.pdf)
- [T02.03 · Consigna y plantilla de la tarea (Word)](docs/referencias/T02_03_GrupoXX_Apellido1Nombre1.docx)
- [Plan de trabajo por integrante](docs/plan.md)
- [Acuerdos de diseño e integración](docs/diseno.md)
- [Avances, pruebas y registros de IA](docs/avances/)
- [Guía de entrega común](docs/entrega.md)

## Arranque en Windows

### 1. Clona el repositorio

Ten instalados **Git**, **Python 3.14** y **PostgreSQL**. Esta guía usa **pgAdmin** para crear la base. Abre PowerShell y sustituye `URL_DEL_REPOSITORIO` por el enlace compartido por el grupo.

```powershell
git clone 'URL_DEL_REPOSITORIO' reservas-hotel
cd reservas-hotel
python --version
```

### 2. Crea una base vacía en pgAdmin

1. Abre pgAdmin y conéctate a tu servidor PostgreSQL local.
2. En el panel izquierdo, haz clic derecho en **Databases → Create → Database**.
3. Escribe `reservas_hotel` en **Database**. En **Owner**, elige la cuenta con la que te conectarás desde PowerShell, por ejemplo `postgres`. Pulsa **Save**.

Cada integrante crea su propia base local. El script de arranque creará las tablas y cargará los perfiles iniciales mediante Alembic.

### 3. Conecta PostgreSQL y arranca FastAPI

En PowerShell, desde la raíz del repositorio, cambia `postgres` si elegiste otro propietario. Introduce la contraseña del usuario de **PostgreSQL** cuando PowerShell la pida. El ejemplo usa el puerto local `5432`.

```powershell
$credencialPg = Get-Credential -UserName 'postgres' -Message 'Contraseña de PostgreSQL'
$clavePgUrl = [uri]::EscapeDataString($credencialPg.GetNetworkCredential().Password)
$env:DATABASE_URL = "postgresql+psycopg://$($credencialPg.UserName):${clavePgUrl}@127.0.0.1:5432/reservas_hotel"
Remove-Variable credencialPg, clavePgUrl
.\iniciar.cmd
```

`iniciar.cmd` prepara `.venv`, instala las dependencias, aplica las migraciones pendientes y arranca la API. Mantén esa terminal abierta. La primera instalación de dependencias requiere conexión a Internet. La URL queda configurada para esa terminal. Si la cierras, vuelve a definirla al arrancar.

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
| La API responde `503` al consultar la base de datos. | Comprueba que el servidor PostgreSQL siga activo y reinicia FastAPI si cambiaste la URL de conexión. |

## Probar habitaciones, clientes y reservas

1. Con el token de administrador, configura los parámetros del hotel y registra una habitación habilitada con `POST /api/v1/habitaciones`. [Datos de ejemplo](#datos-de-ejemplo-para-swagger)
2. Con un usuario de recepción, registra al titular con `POST /api/v1/clientes`. Usa su ID y el de la habitación en `POST /api/v1/reservas`.
3. Vincula un huésped con `POST /api/v1/huespedes`, indicando el ID de la reserva y su nacionalidad. Después prueba el check-in y el check-out desde las rutas de la reserva.
4. Consulta el resultado con `GET /api/v1/clientes/{cliente_id}/historial`. El estado de facturación en ese historial queda pendiente de BE-07.

Los commits de los módulos se conservan en el historial. [Avances de Xavier](docs/avances/xavier-siguachi.md) · [Avances de Angélica](docs/avances/angelica-panama.md) · [Avances de Matías](docs/avances/matias-sinchi.md)

## Datos de ejemplo para Swagger

Los siguientes casos corresponden a los módulos que ya están disponibles. Usa el token del administrador.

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

Consulta `GET /api/v1/parametros-hotel`. Si reenvías el `PUT` con la hora `25:00`, debe responder `422` y conservar los valores guardados. [Resultados de las pruebas de BE-01 y BE-02](docs/avances/daniel-barros.md)

### Movimientos y reportes · BE-09 y BE-10

Cada pago crea su ingreso. Consúltalo con `GET /api/v1/movimientos?tipo=ingreso`. Para los gastos, crea antes una cuenta de clasificación `gasto` y usa su `id` en `POST /api/v1/movimientos/gastos`. Con el perfil `contabilidad` o `administrador`, un alta válida devuelve `201` y repetir el proveedor y el comprobante devuelve `409`.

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

Corrige un gasto con `POST /api/v1/movimientos/{id}/reverso` y el cuerpo `{"motivo": "Compra devuelta"}`. Un ingreso solo se reversa al anular su pago. Después prueba los reportes:

- `GET /api/v1/reportes/libro-diario?fecha_inicio=2026-12-01&fecha_fin=2026-12-31`. Muestra debe, haber, totales y resultado neto.
- `GET /api/v1/reportes/huespedes?numero_habitacion=101`. Lista a los huéspedes de estadías en curso o finalizadas.
- `GET /api/v1/reportes/ocupacion?fecha_inicio=2026-12-01&fecha_fin=2026-12-10&detalle=tipo`. Con 30 noches ocupadas de 50 disponibles calcula 60 %. [Pruebas de BE-09 y BE-10](docs/avances/matias-sinchi.md)

## Pruebas automatizadas

Con `DATABASE_URL` definida para tu **base local de pruebas**, ejecuta estos comandos en PowerShell. El usuario de PostgreSQL debe tener permiso para crear esquemas. Las pruebas de integración crean y retiran sus propios esquemas.

```powershell
$env:HOTEL_TEST_DATABASE_URL = $env:DATABASE_URL
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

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
