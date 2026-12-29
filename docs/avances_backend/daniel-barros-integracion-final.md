# Daniel Barros · BE-11 Integración y calidad

Tarea T02.03 · Grupo 7

## Ajustes de integración

| Requisito | Cambio verificado |
| --- | --- |
| RF-FAC-01 y RF-FAC-02 | La factura incluye la línea de hospedaje y admite servicios adicionales. El cálculo previo no emite una factura. Al emitir, el backend recalcula los subtotales, impuesto y total con los parámetros vigentes, y asigna un número dentro de la transacción. |
| RF-FAC-03 a RF-FAC-05 | Recepción emite y cobra. Administración anula facturas y pagos. La respuesta de factura indica saldo y estado de pago. La referencia repetida identifica el pago previo. El pago, el saldo y el ingreso comparten una transacción. Al anular, el saldo se restaura y se registra el reverso en `movimiento`. |
| RF-CLI-04 y RF-REP-02/03 | El historial muestra habitación y estado de facturación. Se registran las fechas efectivas de entrada y salida. La disponibilidad para el cálculo de ocupación se obtiene por noche a partir del historial de estados de cada habitación. |
| RF-MOV-02 y RF-MOV-03 | El responsable contable registra y reversa gastos. Administración conserva la consulta. Se verifica el rechazo de registros sin ese permiso. |
| Alembic | Se alineó la clave foránea de `factura.moneda` con el esquema existente. La revisión `0009` agrega las líneas, la numeración y el historial operativo. Las facturas anteriores conservan su número, importes, pagos y movimientos. |
| RNF-03 y RNF-04 | Las respuestas de validación señalan en español el campo y la corrección. El comando de respaldo crea un archivo PostgreSQL y permite recuperar una copia de hasta 24 horas en una base separada. |

Las reservas anteriores a `0009` pueden tener fechas efectivas vacías. En esos casos el reporte usa las fechas programadas. El historial de habitaciones toma como punto de partida el estado existente al migrar, porque ese esquema no almacenaba los cambios previos.

## Pruebas y resultados

PostgreSQL 18 temporal, con una base limpia, una base poblada en `0008` y una base de recuperación. La verificación HTTP se ejecutó contra FastAPI con Uvicorn.

| Caso | Resultado esperado | Resultado observado |
| --- | --- | --- |
| Migración limpia y actualización de una base con datos | Alcanzar `0009` y conservar factura, saldo e ingreso. `alembic check` sin diferencias. | Base limpia, actualizada y restaurada sin diferencias. La factura previa de 115,00 conservó el saldo de 65,00, el ingreso de 50,00 y la numeración. Se reconstruyó la línea de dos noches a 50,00. |
| Cliente, habitación, reserva y huésped | Registrar los datos. Rechazar el check-in sin huésped y permitirlo al vincularlo. El check-out deja la reserva finalizada. | Altas con `201`. Check-in sin huésped con `409`, con huésped con `200` y check-out con `200`. El historial y el reporte mostraron la estadía. |
| Factura y pagos | Dos noches de 50,00 más un servicio de 10,00 e impuesto del 15 % dan 126,50. Los pagos de 50,00 y 76,50 dejan estados parcial y pagada. | Se obtuvo subtotal 110,00, impuesto 16,50 y total 126,50. Saldos de 76,50 y 0,00. Se rechazaron la segunda factura, el sobrepago y la referencia repetida. |
| Ingreso, reverso y libro diario | Un ingreso por pago. Anular el segundo pago restaura el saldo a 76,50 y conserva el ingreso original. | Reverso de 76,50, saldo parcial de 76,50, debe de 76,50, haber de 126,50 y neto de 50,00. Las pruebas concurrentes aceptaron un solo pago con la misma referencia. |
| RNF-02 · Disponibilidad | 20 consultas simultáneas con sesión propia, todas en menos de 3 s. | 20 respuestas `200` con 20 habitaciones de prueba. Máximo 0,286 s, media 0,241 s. |
| RNF-02 · Libro diario | 20 consultas simultáneas con sesión propia, todas en menos de 3 s. | 20 respuestas `200` con 503 movimientos de prueba. Máximo 0,596 s, media 0,512 s. |
| RNF-03 · Validaciones | Mensaje en español, campo identificable y datos válidos conservados. | `hora_entrada=25:00` devolvió `422` con el campo y el formato `HH:MM`. El valor 14:00 siguió guardado. Una línea con cantidad cero devolvió `422` con el índice y el campo. |
| RNF-04 · Recuperación | Restaurar una copia de hasta 24 h, volver a consultar la operación y rechazar una copia más antigua. | Copia y restauración correctas. Tras unos 12 s se verificaron por HTTP la reserva finalizada, factura de 126,50, saldo de 76,50 y el libro diario con 503 movimientos. Se rechazó una copia de 25 h. |
| Suite del repositorio | Pasar todas las pruebas automatizadas. | **44 pruebas correctas**. Incluyen permisos, concurrencia, rollback, disponibilidad histórica, ocupación, huéspedes y libro diario. |

El [README](../../README.md) describe cómo ejecutar la suite, aplicar las migraciones y programar el respaldo diario. El simulacro restauró datos de prueba. Para que se creen copias periódicas en la instalación del hotel, hay que activar la tarea programada en el equipo que aloja esa base.

## Evidencia para la rúbrica

| Criterio | Evidencia |
| --- | --- |
| Repositorio documentado | [README](../../README.md), [SRS](../referencias/T02_01_Grupo7.pdf), [SDD](../referencias/T02_02_Grupo7_BarrosDaniel.pdf), [plan con responsables](../plan.md) y [acuerdos de diseño](../diseno.md). |
| Participación del equipo | [BE-01 y BE-02](daniel-barros.md), [BE-03 y BE-04](xavier-siguachi.md), [BE-05 y BE-06](angelica-panama.md), [BE-07 y BE-08](jose-ayala.md) y [BE-09 y BE-10](matias-sinchi.md). Los registros y el historial Git identifican aportes del equipo. |
| Servicios funcionales con Swagger | La API respondió en `/docs`. Las rutas de cálculo, emisión, cobro, movimientos y reportes se probaron por HTTP. [Pruebas de integración](../../tests/test_movimientos_reportes.py). |
| Uso responsable de IA | Declaración del cierre a continuación y registro individual en el anexo del Word. |

## Uso de IA en BE-11

- **Herramienta y alcance.** OpenAI Codex. Contraste con la SRS y la rúbrica, corrección de los pendientes, pruebas de integración, carga y recuperación, y actualización del informe.
- **Extracto del prompt utilizado.** «Listo, ahora que ya está todo en main, revisa qué falta según la SRS y la rúbrica, corrige lo de Alembic y los demás pendientes, prueba el flujo completo y actualiza el Word sin cambiar el formato.»
- **Aclaración.** El nuevo registro corresponde a BE-11 y a la evidencia de RNF-02, RNF-03 y RNF-04.
- **Respuesta incorporada.** Se completaron los ajustes de facturación, reportes y migraciones, se añadió el respaldo recuperable y se verificó el backend en PostgreSQL. El cálculo de líneas y totales es el fragmento asistido de [facturación](../../app/facturacion/service.py).
- **Revisión crítica.** El esquema valida cantidad y precio por línea. El servicio calcula el impuesto y el total, y el repositorio asigna el número en la transacción de emisión. Se corrigió la diferencia entre el modelo y Alembic y se incluyó el guardado del pago en el manejo del conflicto por referencia. La prueba concurrente devolvió un alta y un rechazo. La prueba de migración conservó los importes y los movimientos anteriores.
