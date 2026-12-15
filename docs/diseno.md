# Acuerdos de diseño del backend

La SRS T02.01 fija el comportamiento y los criterios de aceptación. La SDD T02.02 integrada, §§ 4.2–4.4, guía las capas, los modelos y las transacciones. La consigna T02.03 pide implementar el backend siguiendo el esquema modelo, repositorio, controlador y servicio, con Swagger y control de versiones.

## Tecnología y capas

La SDD propuso NestJS para el backend y PostgreSQL para datos. Esta implementación adopta **FastAPI**, que figura entre los frameworks permitidos en T02.03. Conserva **PostgreSQL** y la división en capas. Las pantallas quedan fuera de la entrega de construcción del backend.

Cada módulo puede seguir la distribución actual de `app/sistema`. El **controlador** traduce HTTP a una llamada de servicio y documenta las respuestas. El **servicio** aplica permisos y reglas, coordina repositorios y delimita la transacción de cada operación de negocio. El **repositorio** consulta y guarda datos con la sesión que recibe. El **modelo** define la entidad y su mapeo cuando corresponda. Cada módulo separa sus esquemas HTTP de sus entidades persistentes cuando necesite ambas representaciones.

## Contratos de integración

Estas rutas sirven para coordinar el desarrollo. Cada tarea define sus esquemas y documenta sus respuestas en Swagger al implementar el servicio.

| Módulo | Prefijos propuestos bajo `/api/v1` | Comparte con |
| --- | --- | --- |
| Configuración | `/auth`, `/usuarios`, `/perfiles`, `/cuentas-contables`, `/parametros-hotel` | Usuario activo y permisos por operación. Cuenta activa de hospedaje y parámetros del hotel. |
| Clientes | `/clientes`, `/reservas/{id}/huespedes` | Identificador del titular, huésped vinculado y capacidad acordada con Reservas. |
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

## Fuentes del proyecto

Los nombres y apartados permiten ubicar los documentos en la carpeta de la materia.

| Documento | Apartados de consulta |
| --- | --- |
| `T02_01_Grupo7.pdf` | SRS base, alcance, requisitos por módulo, criterios de aceptación y tabla de cobertura. |
| `T02_02_Grupo7_Integrado.docx` y `T02_02_Grupo7_BarrosDaniel.pdf` | SDD, §§ 4.2–4.4. Consultar las cuatro figuras del PDF al resolver una dependencia entre módulos. |
| `T02_03_GrupoXX_Apellido1Nombre1.docx` | Instrucciones, Figura 1, entregables, rúbrica y anexo de IA. |
