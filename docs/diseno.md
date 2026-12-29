# Acuerdos de diseño del backend

La SRS T02.01 fija el comportamiento y los criterios de aceptación. La SDD T02.02 integrada, §§ 4.2–4.4, guía las capas, los modelos y las transacciones. La consigna T02.03 pide implementar el backend siguiendo el esquema modelo, repositorio, controlador y servicio, con Swagger y control de versiones.

## Tecnología y capas

La SDD propuso NestJS para el backend y PostgreSQL para datos. Esta implementación adopta **FastAPI**, que figura entre los frameworks permitidos en T02.03. Usa **PostgreSQL** en desarrollo e integración y conserva la división en capas. Ahí se verificarán los bloqueos por fila de reservas y pagos simultáneos y la medición de rendimiento. Las pantallas quedan fuera de la entrega de construcción del backend.

Cada módulo puede seguir la distribución actual de `app/sistema`. El **controlador** traduce HTTP a una llamada de servicio y documenta las respuestas. El **servicio** aplica permisos y reglas, coordina repositorios y delimita la transacción de cada operación de negocio. El **repositorio** consulta y guarda datos con la sesión que recibe. El **modelo** define la entidad y su mapeo cuando corresponda. Cada módulo separa sus esquemas HTTP de sus entidades persistentes cuando necesite ambas representaciones.

## Contratos de integración

Estas rutas sirven para coordinar el desarrollo. Cada tarea define sus esquemas y documenta sus respuestas en Swagger al implementar el servicio.

| Módulo | Prefijos propuestos bajo `/api/v1` | Comparte con |
| --- | --- | --- |
| Configuración | `/auth`, `/usuarios`, `/perfiles`, `/cuentas-contables`, `/parametros-hotel` | Usuario activo y permisos por operación. Cuenta activa de hospedaje y parámetros del hotel. |
| Clientes y huéspedes | `/clientes`, `/huespedes` | Identificador del titular, huésped vinculado y capacidad acordada con Reservas. |
| Habitaciones y reservas | `/habitaciones`, `/habitaciones/disponibilidad`, `/reservas` | Identificadores de habitación y reserva, estados y fechas que consumen Clientes, Facturación y Reportes. |
| Facturación y pagos | `/facturas`, `/facturas/{id}/pagos` | Factura vigente para cancelaciones. Operación transaccional de ingresos y reverso con Movimientos. |
| Movimientos y reportes | `/movimientos`, `/reportes` | Origen del ingreso y del reverso, y consultas sobre estadías, huéspedes y ocupación. |

Cada respuesta de error de negocio usará un código estable y un mensaje en español. Usar HTTP `409` para conflictos con el estado o los datos actuales, `404` si el recurso pedido no existe, `401` para sesión inválida y `403` para permisos insuficientes. Adoptar fechas de calendario para noches de reserva, fechas y horas con zona para auditoría y precisión decimal para importes.

## Reglas que cruzan módulos

- **Acceso.** En operaciones protegidas, resolver una cuenta activa y el permiso vigente. Aplicar el cierre por 15 minutos de inactividad y almacenar contraseñas con hash. La inactivación conserva referencias históricas. `RF-CON-01/03/04`, `RNF-01`.
- **Reserva y concurrencia.** Bloquear la habitación antes de verificar y guardar, en la misma transacción. Verificar reservas confirmadas o en curso con `entrada_existente < salida_solicitada` y `salida_existente > entrada_solicitada`. Los intervalos contiguos son válidos. `RF-RES-01/03`.
- **Titular, huéspedes y estadía.** Una reserva tiene un titular y una habitación. Admite huéspedes hasta la capacidad, exige al menos uno para registrar la entrada y permite registrar la salida desde **En curso**. La cancelación parte de **Confirmada**, requiere motivo y ausencia de factura emitida vigente, y conserva historial. Coordinar bloqueo de la reserva en las operaciones que cambian su estado o emiten factura. `RF-CLI-03`, `RF-RES-03/04/05`, `RF-FAC-01/03`.
- **Factura, pago e ingreso.** Admitir una factura emitida vigente por reserva. Bloquear la factura antes de validar el importe y guardar pago, ingreso y saldo en una sola transacción. Validar cuenta activa de ingreso y referencia única por forma de pago, incluidos pagos anulados. Al anular un pago, restaurar el saldo y registrar el reverso del ingreso juntos. `RF-FAC-01/03/04/05`, `RF-MOV-01/03`.
- **Migraciones.** Usar `app.database.Base` como base común. En cada tarea, versionar la migración que introduce su esquema con Alembic. Si se usa generación automática, registrar primero los modelos en la metadata que carga `migrations/env.py`. Coordinar `down_revision` al integrar, mantener una cabecera y probar la cadena desde una base vacía.

## Contrato disponible de acceso

Los controladores pueden reutilizar `Depends(usuario_actual)` para exigir sesión o `Depends(requerir_perfiles(...))` para comprobar los perfiles habilitados por la SRS en cada operación. Ambas dependencias se encuentran en `app/configuracion/controller.py`. Los códigos persistidos son `administrador`, `recepcionista` y `contabilidad`. Usar `usuario.id` como referencia al personal que registra una operación.

La migración `0001` incorpora el catálogo de perfiles y las tablas de usuario y sesión. Las contraseñas se guardan con Argon2. La API emite un token aleatorio para Swagger y guarda su huella en PostgreSQL. Cada petición protegida consulta el perfil vigente y actualiza la última actividad. Transcurridos 15 minutos de inactividad la sesión caduca. Desactivar una cuenta revoca sus sesiones y conserva el mismo ID.

## Contrato disponible de cuentas y parámetros

La migración `0002` crea `cuenta_contable`, el catálogo inicial de monedas USD y EUR y la fila única de `parametros_hotel`. El administrador completa su configuración desde Swagger. Los cambios se guardan en conjunto después de validar la moneda, los campos y la cuenta de ingreso. Administración mantiene el plan de cuentas y contabilidad puede consultarlo.

Los servicios de facturación y movimientos usarán las siguientes funciones de `app/configuracion/service.py` con la **misma sesión** en la que guardan su operación.

| Operación | Llamada |
| --- | --- |
| Emitir una factura | `preparar_operacion_monetaria(db)` devuelve los parámetros que deben quedar registrados en la operación, como moneda e impuesto. |
| Registrar el ingreso de un cobro | `preparar_cuenta_para_movimiento(db, "ingreso")` devuelve la cuenta de hospedaje activa. |
| Registrar un gasto | `preparar_cuenta_para_movimiento(db, "gasto", cuenta_id)` valida la cuenta seleccionada y devuelve su ID. |

Las funciones dejan los cambios pendientes hasta el `commit` de la operación original. Así se conserva la moneda después de la primera operación monetaria y el código y la clasificación de una cuenta después de su primer movimiento. Si se revierte la transacción, también se revierten esas marcas. Cada movimiento guardará una clave foránea a `cuenta_contable.id`. Para un reverso se reutiliza la cuenta del movimiento original según RF-MOV-03, incluso si quedó inactiva. Si se desactiva la cuenta elegida para hospedaje, un nuevo cobro queda bloqueado hasta seleccionar una cuenta de ingreso activa.

## Contrato disponible de movimientos y reportes

La migración `0008` crea `movimiento` y reemplaza la tabla provisional `movimiento_pago`. Ingresos y gastos se guardan con importe positivo y los reversos con el signo contrario. Un movimiento no se edita ni se elimina.

Pagos usa estas funciones de `app/movimientos/service.py` con la **misma sesión** del cobro. Ninguna confirma la transacción.

| Operación | Llamada |
| --- | --- |
| Registrar el ingreso de un pago | `registrar_ingreso_de_pago(db, pago, factura, usuario)`. El pago debe tener `id` (`flush`). Valida la cuenta de hospedaje activa y rechaza un segundo ingreso para el mismo pago. |
| Anular un pago | `registrar_reverso_de_ingreso(db, pago, motivo, usuario)`. Reutiliza la cuenta del ingreso original, incluso si quedó inactiva. |

Los gastos se registran con `POST /movimientos/gastos` y se corrigen con `POST /movimientos/{id}/reverso`. Los ingresos solo se reversan al anular el pago. Los reportes son consultas de solo lectura sobre `movimiento`, reservas, huéspedes y habitaciones.

## Cierre de integración

En `0009`, cada factura guarda las líneas emitidas. El cálculo previo recibe las líneas adicionales y toma la tarifa y las noches de la reserva. En la emisión, la fila de numeración se bloquea y su avance se guarda en la misma transacción que la factura. El estado de pago se obtiene del total y del saldo.

Las fechas reales de entrada y salida complementan las programadas. El reporte de ocupación cruza cada noche con el historial del estado operativo. Para los datos previos a `0009` se usa la fecha programada si falta la real y el estado operativo al migrar como punto de partida.

## Fuentes del proyecto

| Documento | Apartados de consulta |
| --- | --- |
| [SRS T02.01 (PDF)](referencias/T02_01_Grupo7.pdf) | Alcance, requisitos por módulo, criterios de aceptación y tabla de cobertura. |
| [SDD T02.02 (PDF)](referencias/T02_02_Grupo7_BarrosDaniel.pdf) | §§ 4.2–4.4. Consultar las cuatro figuras al resolver una dependencia entre módulos. |
| [Consigna T02.03 (Word)](referencias/T02_03_GrupoXX_Apellido1Nombre1.docx) | Instrucciones, Figura 1, entregables, rúbrica y anexo de IA. |
| [Informe T02.04 (PDF)](referencias/T02_04_Grupo7_BarrosDaniel.pdf) | Trazabilidad SRS–SDD–Pruebas unitarias, casos `CU-01` a `CU-52` y reporte `Coverage.py` (`80,90 %` métodos / `92,42 %` global). |

## Verificación unitaria (T02.04) y notas para el Frontend

- **Aislamiento por capas:** la separación en `controller`, `service`, `repository`, `model` y `schema` permitió ejecutar **55 pruebas unitarias aisladas** en `tests/unit/` sin PostgreSQL usando `unittest.mock`, logrando **100 % de cobertura de métodos** en `service` (73/73), `controller` (48/48), `model` (6/6), `schema` (5/5), `main` (9/9) y `database` (3/3), además de 100 % en los repositorios de `habitaciones` y `reservas`.
- **Integración con el próximo Frontend:** la API expone su contrato completo en `/docs` bajo `/api/v1` con autenticación `Bearer` (caducidad a los 15 minutos) y mensajes de error en español en el campo `detail` (`RNF-03`). Al iniciar el desarrollo del cliente web (React según la SDD T02.02), el único ajuste previo en backend consiste en habilitar `CORSMiddleware` en `app/main.py` para el origen local del frontend.
