# Avances de José Ayala

Tarea T02.03 · Grupo 7 (BE-07 Facturas y BE-08 Pagos)

## Implementación

| Avance | Resultado | Requisito |
| --- | --- | --- |
| BE-07 · Facturas | Emisión desde reserva, cálculo de impuesto configurable, saldo inicial, anulación con auditoría y una sola factura emitida vigente por reserva. | `RF-FAC-01–03` |
| BE-08 · Pagos | Registro parcial o total, rechazo de exceso y referencia repetida, actualización transaccional del saldo y anulación con restauración y reverso. | `RF-FAC-04/05` |
| Integración | Rutas Swagger bajo `/api/v1`, permisos por perfil y migración Alembic `0007`. La operación contable de ingreso/reverso queda registrada en `movimiento_pago` con la cuenta configurada. | `RF-MOV-01/03` |

## Rutas

- `POST /api/v1/reservas/{reserva_id}/factura`
- `GET /api/v1/facturas`
- `POST /api/v1/facturas/{factura_id}/anular`
- `POST /api/v1/facturas/{factura_id}/pagos`
- `POST /api/v1/facturas/{factura_id}/pagos/{pago_id}/anular`

## Pruebas manuales

Pendiente ejecutar en Swagger con PostgreSQL configurado. Casos previstos: emitir con impuesto, repetir emisión, pagar parcialmente y verificar saldo, exceder saldo, repetir referencia incluso anulada, anular factura con pago vigente y anular pago restaurando saldo y registrando reverso.

## Integración pendiente con BE-09

Al momento de esta implementación el repositorio no contiene `app/movimientos/` ni la migración BE-09. Para mantener la atomicidad requerida, se añadió el registro mínimo `movimiento_pago` dentro de la misma transacción del pago. Cuando BE-09 esté disponible, su API debe consumir o reemplazar esta tabla manteniendo la transacción compartida y sin duplicar ingresos.

**Actualización con BE-09.** La migración `0008` traslada esos registros a `movimiento` y elimina `movimiento_pago`. `registrar_pago()` y `anular_pago()` llaman ahora a `registrar_ingreso_de_pago()` y `registrar_reverso_de_ingreso()` dentro de la misma transacción. Detalle en el [avance de Matías](matias-sinchi.md).

## Uso de IA

- **Herramienta y alcance.** OpenAI Codex; lectura de `docs/plan.md` y `docs/diseno.md`, implementación en capas de facturación y pagos, y conexión con la reserva y configuración.
- **Prompt exacto.** «Lee los docs y completa mi parte porfavor».
- **Respuesta incorporada.** Módulo `app/facturacion/`, migración `0007_facturacion.py`, registro de rutas en FastAPI e integración de factura vigente con cancelación de reserva.
- **Revisión crítica.** La factura bloquea la reserva al emitir; el pago bloquea la factura y guarda pago, saldo e ingreso en una transacción. La anulación del pago conserva el ingreso original y registra un reverso usando la misma cuenta. La migración usa una restricción parcial PostgreSQL para permitir historial de facturas anuladas y limitar a una vigente. Falta ejecutar estas rutas sobre PostgreSQL en este entorno, que no tiene instaladas las dependencias Python.
