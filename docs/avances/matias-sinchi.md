# Avances de Matías Sinchi

Tarea T02.03 · Grupo 7 (BE-09 Movimientos y BE-10 Reportes)

## Implementación

| Avance | Resultado | Requisito |
| --- | --- | --- |
| **BE-09 · Movimientos** | Tabla `movimiento` inmutable con ingresos, gastos y reversos. Cada pago genera un único ingreso con el concepto «Cobro factura N.º X – reserva Y». El gasto exige fecha no futura, cuenta de gasto activa y proveedor + comprobante únicos. El reverso guarda el importe con signo contrario en la cuenta original, una sola vez y con motivo. | `RF-MOV-01–03` |
| **BE-10 · Reportes** | Libro diario con debe, haber, totales y resultado neto. Registro de huéspedes con filtros por fechas y habitación, de la entrada más reciente a la más antigua. Ocupación diaria o por tipo de habitación. | `RF-REP-01–03` |
| Integración con BE-08 | Pagos usa `registrar_ingreso_de_pago()` y `registrar_reverso_de_ingreso()` con la sesión y la transacción del cobro. Pago, ingreso y saldo se confirman juntos o se revierten juntos. | `RF-FAC-04/05`, `RF-MOV-01/03` |
| Migración `0008` | Crea `movimiento`, traslada los ingresos y reversos de la tabla provisional `movimiento_pago` de la `0007` y la elimina. Tiene `downgrade`. | — |

## Rutas

Todas bajo `/api/v1`. Permisos: `contabilidad` y `administrador` en movimientos y libro diario, `recepcionista` y `administrador` en huéspedes, solo `administrador` en ocupación.

- `GET /movimientos` (filtros `fecha_desde`, `fecha_hasta`, `tipo`, `cuenta_id`) y `GET /movimientos/{movimiento_id}`
- `POST /movimientos/gastos`
- `POST /movimientos/{movimiento_id}/reverso`
- `GET /reportes/libro-diario?fecha_inicio&fecha_fin`
- `GET /reportes/huespedes` (opcionales `fecha_inicio`, `fecha_fin`, `numero_habitacion`)
- `GET /reportes/ocupacion?fecha_inicio&fecha_fin&detalle=diario|tipo`

## Decisiones de diseño

- **Un solo registro contable.** `movimiento` reemplaza a `movimiento_pago`. El importe se guarda con signo: ingresos y gastos positivos, reversos negativos. Las restricciones de la base impiden un reverso sin original o sin motivo, un segundo reverso del mismo movimiento y un segundo ingreso del mismo pago.
- **Debe y haber del libro diario.** Los gastos y los reversos de ingresos van al debe. Los ingresos y los reversos de gastos van al haber. El resultado neto es haber − debe.
- **Fecha de un movimiento.** Es la fecha de calendario en la zona horaria de los parámetros del hotel.
- **Los ingresos no se reversan a mano.** Solo la anulación del pago crea su reverso (`RF-MOV-03`). `POST /movimientos/{id}/reverso` rechaza ingresos y reversos con `409`.
- **Concurrencia.** El reverso bloquea el movimiento original con `FOR UPDATE`. Con cuatro solicitudes simultáneas, una devuelve `201` y las otras `409`.
- **Ocupación.** Cada fecha del rango cuenta como una noche. Las noches disponibles suman las habitaciones habilitadas por día. Las ocupadas provienen de estadías `en_curso` o `finalizada`. Sin habitaciones habilitadas responde `409` con el aviso de configuración incompleta. El rango máximo es de 366 días.

### Limitaciones conocidas

- El sistema no guarda el historial de cambios de estado de una habitación. Las noches disponibles usan las habitaciones habilitadas **en el momento de la consulta**.
- Las reservas solo guardan fechas de calendario, sin hora real de check-in o check-out. El registro de huéspedes muestra `fecha_entrada` y `fecha_salida` de la reserva.
- Las reservas `confirmada` no cuentan como ocupación ni aparecen en el registro de huéspedes.

## Pruebas

Se añadió [tests/test_movimientos_reportes.py](../../tests/test_movimientos_reportes.py) con 15 casos. Se ejecutó la suite completa contra PostgreSQL 17 en un contenedor temporal: **41 pruebas, todas correctas** (26 previas y 15 nuevas). La migración `0008` se comprobó también con datos reales de `movimiento_pago` (`upgrade`, `downgrade` y nuevo `upgrade`).

| Prueba | Resultado esperado | Resultado obtenido |
| --- | --- | --- |
| Pago de 50,00 sobre la factura de 126,50 con referencia `TX-001`. | Un único ingreso de 50,00 con esa referencia y el concepto «Cobro factura N.º … – reserva …». Aparece en el libro diario del día. Repetir la referencia da `409` y no crea otro ingreso. | Coincide. |
| Pago cuando la cuenta de hospedaje está inactiva. | `409`. No se guarda el pago ni el ingreso y el saldo sigue en 126,50. | Coincide. |
| Anular un pago. | Reverso de −50,00 en la cuenta original, vinculado al ingreso y con el motivo. El ingreso original no cambia. El neto del día es 0,00. | Coincide. |
| Reversar a mano un ingreso o un reverso. | `409`. | Coincide. |
| Gasto de 35,00 con comprobante `001-001-000123`. | `201`. Repetir proveedor y comprobante da `409` e indica el gasto ya registrado. El mismo comprobante con otro proveedor es válido. | Coincide. |
| Gasto con fecha futura, importe 0,00 o con tres decimales, texto en blanco o con caracteres nulos. | `422`. | Coincide. |
| Gasto con una cuenta de ingreso, una cuenta inactiva o una cuenta inexistente. | `409`, `409` y `404`. | Coincide. |
| Reversar el gasto de 35,00 y repetirlo. | Movimiento de −35,00 vinculado al original, neto 0,00 y `409` en el segundo reverso. | Coincide. |
| Cuatro reversos simultáneos del mismo gasto. | Un `201` y tres `409`. | Coincide. |
| Libro diario con fecha de inicio posterior al cierre. | `422`. | Coincide. |
| Libro diario de un período sin movimientos. | `200`, totales en 0,00 y «No se encontraron movimientos para el período seleccionado». | Coincide. |
| Libro diario con un gasto del día anterior, un ingreso y un gasto de hoy. | Orden cronológico, debe 45,00, haber 50,00 y neto 5,00. | Coincide. |
| Registro de huéspedes con tres estadías y una reserva sin check-in. | Orden por entrada descendente, filtros por habitación y por rango, y exclusión de la reserva confirmada. Una habitación sin ocupación devuelve el aviso. Una inexistente devuelve `404`. | Coincide. |
| Ocupación con 30 noches ocupadas de 50 disponibles (una habitación en mantenimiento no cuenta). | 60,00 %. Detalle por tipo: Doble 66,67 % y Suite 50,00 %. | Coincide. |
| Ocupación sin habitaciones habilitadas. | `409` con «Configuración incompleta». | Coincide. |
| Permisos de cada ruta. | `401` sin sesión y `403` con un perfil no autorizado. | Coincide. |
| Rendimiento del libro diario con 50 000 movimientos en un año. | Menos de 3 s. | 0,89 s. |

Quedan pendientes los casos de usuarios simultáneos de `RNF-02` que coordina BE-11.

## Pruebas de las rutas contra la API en ejecución

Se arrancó la API con `uvicorn` sobre PostgreSQL 17, con una base nueva y las migraciones aplicadas. Se comprobó que `/docs` carga y lista las siete rutas nuevas. Después se ejecutó el recorrido completo con peticiones HTTP, las mismas que envía Swagger, y los 28 casos dieron el resultado esperado. No se usó la interfaz gráfica de `/docs`.

| Ruta y prueba | Resultado esperado | Resultado obtenido |
| --- | --- | --- |
| `POST /facturas/{id}/pagos` con 50,00 sobre 126,50, referencia `TX-001`. | `201` y un ingreso de 50,00 con esa referencia. | `201`. `GET /movimientos?tipo=ingreso` devolvió un ingreso con el concepto «Cobro factura N.º FAC-000001 – reserva RES-0001». |
| Repetir la referencia y pagar 999,00. | `409` en ambos casos. | `409` y `409`. |
| `GET /movimientos` sin sesión y con perfil recepcionista. | `401` y `403`. | `401` y `403`. |
| `POST /movimientos/gastos` con 35,00 y comprobante `001-001-000123`. | `201`. | `201`. |
| Repetir proveedor y comprobante. | `409` que indica el gasto ya registrado. | `409`: «El comprobante 001-001-000123 del proveedor Limpieza SA ya está registrado en el gasto N.º 2.» |
| Gasto con fecha futura, importe 0 o cuenta de ingreso. | `422`, `422` y `409`. | `422`, `422` y `409`. |
| `POST /movimientos/{id}/reverso` sobre el gasto y repetirlo. | `201` con −35,00 y luego `409`. | `201` con importe `-35.00` y luego `409`. |
| Reverso manual de un ingreso. | `409`. | `409`. |
| `GET /movimientos/99999`. | `404`. | `404`. |
| `GET /reportes/libro-diario` del día con ingreso, gasto y reverso. | Debe 35,00, haber 85,00 y neto 50,00. | Debe 35,00, haber 85,00 y neto 50,00. |
| Libro diario con inicio posterior al cierre y con un período sin movimientos. | `422` y el aviso «No se encontraron movimientos…». | `422` y el aviso esperado. |
| Anular el pago de 50,00 y repetir el libro diario. | Un reverso de ingreso de 50,00 en el debe y neto 0,00. | Reverso de 50,00 en el debe y neto 0,00. |
| `GET /reportes/huespedes` con dos estadías en curso y una reserva solo confirmada. | Orden por entrada descendente, sin la reserva confirmada. | Beto Ruiz (habitación 102) y Ana Torres (habitación 101). |
| Huéspedes de una habitación sin ocupación, de una inexistente y con perfil contabilidad. | Aviso, `404` y `403`. | «No existen registros para la habitación 103 en el período seleccionado», `404` y `403`. |
| `GET /reportes/ocupacion` de 4 días con 3 habitaciones habilitadas y una en mantenimiento. | 12 noches disponibles y 6 ocupadas: 50,00 %. | 12, 6 y 50,00 %. |
| Ocupación por tipo, `detalle` inválido y perfil recepcionista. | Doble 75,00 % y Suite 0,00 %, luego `422` y `403`. | Doble 6 de 8 (75,00 %), Suite 0 de 4 (0,00 %), `422` y `403`. |

Falta repetir estos casos desde la interfaz gráfica de Swagger.

## Uso de IA

- **Herramienta y alcance.** Claude Code. Lectura de `docs/plan.md`, `docs/diseno.md`, la SRS (`RF-MOV-01–03` y `RF-REP-01–03`) y el código existente. Implementación de BE-09 y BE-10, migración `0008`, integración con Pagos, pruebas y este registro.
- **Prompt exacto.** «en este repo tengo que hacer una practica en el .md esta lo que tengo que hcer yo matias, realiza y dime que hciste».
- **Respuesta incorporada.** Módulos `app/movimientos/` y `app/reportes/`, cambios en `app/facturacion/` y `app/main.py`, migración `0008_movimientos.py` y `tests/test_movimientos_reportes.py`. Fragmento de referencia para el anexo: `crear_reverso()` en [app/movimientos/service.py](../../app/movimientos/service.py).
- **Revisión crítica (borrador; Matías debe contrastarlo y reescribirlo con sus palabras).** El controlador valida el perfil, el servicio aplica las reglas y el repositorio consulta con la sesión recibida. `crear_reverso()` no confirma la transacción, de modo que comparte la del pago o la del reverso manual. Reutiliza la cuenta original aunque esté inactiva y se apoya en `FOR UPDATE` y en una restricción única para impedir un segundo reverso. Corrección incorporada durante la revisión: `StringConstraints` recorta los espacios después de comprobar el largo mínimo, así que un comprobante `"  "` se aceptaba vacío. Se añadió `rechazar_vacio()` y una prueba de regresión.
