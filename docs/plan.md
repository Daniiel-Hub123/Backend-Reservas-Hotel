# Plan de trabajo T02.03

La meta es entregar un backend para el sistema interno de reservas de un hotel. El reparto propuesto parte de los módulos que trabajó cada integrante en T02.01 y deja un responsable para cada conjunto de requisitos. Los ID de este plan se pueden usar como tareas de seguimiento al habilitar el repositorio compartido.

## Reparto del backend

| Tarea y responsable | Alcance y dependencia | Criterio para cerrar |
| --- | --- | --- |
| **BE-01 · Daniel Barros · Acceso** | `RF-CON-01–04`, `RNF-01`. Sesiones, usuarios, perfiles y permisos. Publicar primero el contrato que usarán los demás módulos. | Una cuenta activa con credenciales válidas inicia sesión. La inactivación, los cambios de perfil y los 15 minutos de inactividad se comprueban en operaciones protegidas. |
| **BE-02 · Daniel Barros · Configuración contable y del hotel** | `RF-CON-05–07`. Cuentas contables y parámetros. Comparte con Reservas y Facturación los horarios, el impuesto y la cuenta de hospedaje según corresponda. | Rechaza códigos duplicados y configuraciones inválidas. Conserva las referencias al inactivar cuentas y valida la cuenta de ingreso configurada. |
| **BE-03 · Xavier Siguachi · Habitaciones y disponibilidad** | `RF-RES-01/02`. Catálogo, estado operativo y consulta. Coordinar datos de reservas activas con BE-04. | Una habitación en mantenimiento se excluye. Una reserva del 10 al 12 deja libre del 12 al 14, pero se solapa con el 11 al 13. |
| **BE-04 · Xavier Siguachi · Reservas y estadías** | `RF-RES-03–05`. Requiere BE-03 y el contrato de cliente titular y huéspedes de BE-05/06. Coordinar factura vigente con BE-07. | Se confirma una sola solicitud si dos coinciden. El ingreso requiere huésped, la salida parte de En curso y la cancelación libera fechas y conserva el historial. |
| **BE-05 · Angélica Panamá · Clientes** | `RF-CLI-01/02/04`. Registro, consulta y actualización. El historial integra las reservas y estadías de BE-04. | Rechaza el duplicado por tipo y número de documento. El historial del titular refleja sus reservas y estados, incluida una cancelación. |
| **BE-06 · Angélica Panamá · Huéspedes** | `RF-CLI-03`. Requiere BE-03/04/05. Acordar con Xavier la FK de reserva, el límite por capacidad y la interfaz usada por el registro de entrada. | Vincula a los huéspedes con su reserva y rechaza altas que exceden la capacidad. El titular puede figurar también como huésped. |
| **BE-07 · José Ayala · Facturas** | `RF-FAC-01–03`. Requiere BE-02/04/05. Acordar con Xavier la consulta de factura vigente. | Una sola factura emitida vigente por reserva. Totales según líneas e impuesto. La anulación conserva histórico y exige ausencia de pagos vigentes. |
| **BE-08 · José Ayala · Pagos** | `RF-FAC-04/05`. Requiere BE-07 y el contrato de ingreso y reverso de BE-09. | Sobre 126,50, pagar 50,00 deja 76,50. Rechaza un cobro superior y la referencia repetida. Pago, ingreso y saldo se confirman juntos o se revierten juntos. |
| **BE-09 · Matías Sinchi · Movimientos** | `RF-MOV-01–03`. Requiere cuentas de BE-02. Coordina con BE-08 el ingreso y reverso dentro de la transacción de cobro. | Cada pago confirmado genera un ingreso único. Rechaza comprobantes duplicados según la SRS y conserva el movimiento original al registrar un reverso. |
| **BE-10 · Matías Sinchi · Reportes** | `RF-REP-01–03`. Requiere BE-04/06/09. | Genera libro diario, registro de huéspedes y ocupación con los filtros de la SRS. Si se usan 30 noches de 50 disponibles, calcula 60 %. |
| **BE-11 · Daniel coordina · Integración y calidad** | `RNF-02–04`. Cada responsable aporta pruebas y corrige su módulo. | Comprueba disponibilidad y libro diario en menos de 3 s con hasta 20 usuarios simultáneos, mensajes en español, respaldo diario y recuperación con una copia de hasta 24 h de antigüedad. |

## Orden de integración

1. **Contratos y datos base.** Daniel publica los contratos de acceso y configuración. Xavier y Angélica desarrollan el catálogo de habitaciones y el registro de clientes en paralelo. José y Matías pactan qué recibe el registro de ingreso y cómo comparte la transacción de pago.
2. **Operación del hotel.** Xavier y Angélica integran disponibilidad, reservas, huéspedes y estadías. José conecta la emisión de facturas a la reserva. Matías desarrolla cuentas de movimiento, gastos y reversos sobre la configuración acordada.
3. **Cobros y reportes.** José y Matías unen pagos, ingresos y reversos. Matías conecta los reportes a los datos de estadías y movimientos. Cada responsable incorpora sus ejemplos y errores en Swagger.
4. **Verificación y entrega.** Ejecutar el recorrido cliente → reserva → estadía → factura → pago → ingreso → libro diario. Probar también reservas y pagos simultáneos, cancelación con factura vigente y fallo al escribir el ingreso. Reunir evidencia de los cinco integrantes y preparar el PDF individual.

Los bloques indican dependencias. El equipo puede trabajar en paralelo una vez acordados los contratos de cada módulo.

## Seguimiento en Git

- **Registro por integrante.** Consulta la implementación de BE-01 y BE-02, sus pruebas y el registro de IA en el [avance de Daniel](avances_backend/daniel-barros.md). Los contratos usados por los módulos están en los [acuerdos de diseño](diseno.md).
- **Integración hasta BE-06.** Habitaciones y Reservas se incorporaron mediante los PR #1 y #2 de Xavier. Los commits `b0fc5a4` y `7d0ac5e` conservan la implementación y el registro de Angélica. Reservas consulta al titular y a los huéspedes vinculados.
- **Integración de BE-07 y BE-08.** El commit `e41f3e7` incorpora [Facturas y Pagos](avances_backend/jose-ayala.md). El cierre de BE-11 verifica el estado de facturación del historial y el bloqueo de la cancelación con factura vigente.
- **Integración de BE-09 y BE-10.** Movimientos sustituye a `movimiento_pago` mediante la migración `0008` y Pagos lo usa en la transacción del cobro. Reportes consulta movimientos, estadías, huéspedes y habitaciones. Consulta el [avance de Matías](avances_backend/matias-sinchi.md).
- **Ramas y cambios.** Vincular cada rama y contribución con su ID, por ejemplo `feature/be-08-pagos`. Al integrar, incluir el requisito, un caso permitido, un rechazo relevante, las migraciones y las rutas OpenAPI afectadas.
- **Revisión.** Para cambios entre módulos, pedir revisión al responsable del módulo relacionado. En el repositorio compartido, conservar el enlace a la tarea y a la contribución de cada integrante.
- **Cierre de BE-11.** Los ajustes de integración, las pruebas de carga y el simulacro de recuperación se documentan en el [avance final de Daniel](avances_backend/daniel-barros-integracion-final.md).

## Verificación para la entrega

| Módulos | Resultado observado |
| --- | --- |
| BE-01 y BE-02 | Se comprobaron sesiones, cambio de perfil, inactivación, código contable duplicado y rechazo de parámetros inválidos. |
| BE-03 y BE-04 | Se comprobó la disponibilidad con solapamientos, el rechazo de la doble reserva y las reglas de cancelación, check-in y check-out. |
| BE-05 y BE-06 | La API rechazó documentos repetidos y excesos de capacidad. El historial muestra la habitación, el estado de la reserva y su facturación. |
| BE-07 y BE-08 | Se verificaron las líneas y totales, el bloqueo de facturas duplicadas, los pagos parciales y las anulaciones. Dos cobros simultáneos que superaban el saldo juntos produjeron un alta y un rechazo. |
| BE-09 y BE-10 | El pago generó un ingreso y su anulación, un reverso. Al forzar un fallo de escritura del ingreso, no quedaron ni el pago ni el movimiento y se conservó el saldo. Se verificaron libro diario, huéspedes y ocupación. |
| BE-11 | El arranque de Windows aplicó `0009` en una base vacía, Swagger respondió y Alembic quedó sin diferencias. El [avance final](avances_backend/daniel-barros-integracion-final.md) reúne las mediciones y la recuperación. El respaldo diario requiere activar la tarea en el equipo de instalación. |

## Continuación T02.04 · Pruebas unitarias y cobertura (completado)

Sobre el backend integrado de T02.03 se incorporó la suite de pruebas unitarias aisladas en `tests/unit/` (`unittest` + `unittest.mock`), la configuración reproducible de `Coverage.py` (`.coveragerc`) y la auditoría por método (`scripts/cobertura_metodos.py`).

| Integrante | Commit en `main` | Bloque verificado en T02.04 | Requisitos SRS |
| --- | --- | --- | --- |
| **Daniel Barros** | `da26da9`, `985621b`, `48770d7` | Configuración de cobertura, `sistema`, `main`, `database`, `configuracion`, guía, README e informe PDF | `RF-CON-01–07`, `RNF-01`, `RNF-03` |
| **Xavier Siguachi** | `5f6a478` | `habitaciones` y `reservas` (servicios, controladores y repositorios al 100 %) | `RF-RES-01–05` |
| **Angélica Panamá** | `0792042` | `clientes`, historial del titular y `huespedes` | `RF-CLI-01–04` |
| **José Ayala** | `ecd24e3` | `facturacion` (cálculo, emisión, pagos parciales y anulaciones) | `RF-FAC-01–05` |
| **Matías Sinchi** | `137c849` | `movimientos` (ingresos, gastos, reversos) y `reportes` | `RF-MOV-01–03`, `RF-REP-01–03` |

- **Resultado final verificado sin PostgreSQL:** `99` pruebas descubiertas (`64` aprobadas, `0` fallos, `35` de integración omitidas), **161/199 métodos cubiertos (`80,90 %`, mínimo exigido `60 %`)** y **`92,42 %`** en `Coverage.py`. Ver [guía de pruebas unitarias](Guia_Pruebas_Unitarias.md) e [informe PDF T02.04](referencias/T02_04_Grupo7_BarrosDaniel.pdf).
- **Próxima fase (Frontend):** el backend `/api/v1` queda listo para ser consumido desde la capa de presentación (React según la SDD T02.02), habilitando `CORSMiddleware` en `app/main.py` al iniciar el desarrollo de pantallas por perfil.
