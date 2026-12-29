# Avances de Xavier Siguachi

Tarea T02.03 · Grupo 7

## Implementación

| Avance | Resultado | Commit |
| --- | --- | --- |
| **BE-03 · Catálogo de habitaciones (`RF-RES-02`)** | Implementé la migración `0003` (`habitacion`), el modelo, los esquemas, el repositorio, el servicio y el controlador bajo `/api/v1/habitaciones` (alta, consulta y cambio de estado operativo protegidos para `administrador`), mensajes de validación en español y pruebas en PostgreSQL. | `a783d5e` |
| **BE-03 · Disponibilidad (`RF-RES-01`)** | Implementé la ruta `GET /api/v1/habitaciones/disponibilidad` con filtros opcionales de `tipo` y `capacidad_minima`, integración con `parametros_hotel` (`RF-CON-07`), exclusión de habitaciones no habilitadas, regla de solapamiento `[entrada, salida)` preparada para `BE-04` y pruebas automatizadas. | `3e90710` |
| **BE-04 · Creación y consulta de reservas (`RF-RES-03`)** | Implementé la migración `0004` (`reserva` y secuencia `reserva_codigo_seq`), el modelo, los esquemas, el repositorio, el servicio y el controlador bajo `/api/v1/reservas`, con bloqueo `FOR UPDATE` sobre la habitación para concurrencia, conexión real con `BE-03` y gancho de validación para `BE-05`. | `9279a02` |
| **BE-04 · Cancelación y estados de estadía (`RF-RES-04` y `RF-RES-05`)** | Implementé `POST /api/v1/reservas/{id}/cancelar`, `check-in` y `check-out` con bloqueo `FOR UPDATE` sobre la reserva, auditoría de cancelación, liberación de fechas, ganchos para factura vigente (`BE-07`) y huéspedes (`BE-06`), y pruebas en PostgreSQL. | `e70fe58` |

## Pruebas verificadas

Ejecuté las **24 pruebas automatizadas** con `unittest` sobre mi instalación local de PostgreSQL (`OK`), cubriendo `app/sistema`, `app/configuracion` (`BE-01`/`BE-02`), `app/habitaciones` (`BE-03`) y `app/reservas` (`BE-04`), además de comprobar el arranque en Swagger (`GET /salud` `200`, caducidad de sesión `401` tras 15 minutos). [Pruebas de habitaciones](../../tests/test_habitaciones.py) · [Pruebas de reservas](../../tests/test_reservas.py)

| Módulo y prueba | Resultado esperado | Resultado obtenido |
| --- | --- | --- |
| **RF-RES-02.** Registrar habitación `204` (Doble, capacidad `2`, tarifa `65.00`, habilitada) como `administrador` y repetir el número. | `201` al crear, `200` al consultar (también desde `recepcionista`), `403` si un `recepcionista` intenta crear y `409` al duplicar el número. | Confirmé en PostgreSQL que creó la `204`, rechazó el duplicado (`102A`) con `409` y validó los permisos (`401`/`403`). |
| **RF-RES-02.** Enviar datos inválidos (`capacidad_maxima <= 0`, `tarifa_noche <= 0` o más de 2 decimales, estado inválido o carácter nulo). | `422` con mensaje claro en español indicando cómo corregir el campo. | Comprobé que todos los casos devolvieron `422` con los mensajes esperados en español. |
| **RF-RES-02.** Cambiar estado operativo a `mantenimiento` o `fuera_de_servicio` sin y con reservas vigentes en conflicto. | `200` cuando no hay conflictos; `409` indicando las reservas en conflicto y conservando el estado `habilitada` si existen reservas vigentes. | Confirmé que bloqueó el cambio con `409` listando `RES-0001, RES-0002` y permitió las transiciones válidas sin conflictos. |
| **RF-RES-01.** Consultar disponibilidad sin parámetros del hotel y con fechas inválidas (pasadas o `fecha_salida <= fecha_entrada`). | `404` sin parámetros configurados (`RF-CON-07`); `422` con fechas inválidas o `capacidad_minima <= 0`; acceso permitido a `administrador`, `recepcionista` y `contabilidad`. | Verifiqué `404` antes de configurar `BE-02`, `422` en fechas/filtros inválidos y `200` con los tres perfiles. |
| **RF-RES-01.** Consultar disponibilidad filtrando estado, `tipo`, `capacidad_minima` y solapamiento de reserva del 10 al 12. | Excluye `mantenimiento` y `fuera_de_servicio`. Con reserva del 10 al 12, deja libre del 12 al 14 y excluye del 11 al 13. Si no hay resultados, devuelve `"No existen habitaciones disponibles para las fechas seleccionadas"`. | Confirmé que la `204` apareció del 12 al 14, quedó excluida del 11 al 13, respetó los filtros y mostró el mensaje exacto sin resultados. |
| **RF-RES-03.** Crear reserva de 2 noches en la habitación `102` (tarifa `50.00`) como `recepcionista` y lanzar dos solicitudes simultáneas solapadas (`15–17` y `16–18`). | `201` con `RES-0001`, estado `confirmada`, `noches = 2`, `total_estimado = 100.00`; `403` para otros perfiles; ante solicitudes simultáneas responde `[201, 409]`. | Comprobé todos los cálculos, permisos y el bloqueo `FOR UPDATE` en PostgreSQL: en solicitudes concurrentes solo se confirmó una (`[201, 409]`) y se integró con `RF-RES-01` y `RF-RES-02`. |
| **RF-RES-04.** Cancelar una reserva confirmada con motivo vacío, con factura vigente y con motivo válido (`"Solicitud del cliente"`). | `422` si el motivo está vacío o solo con espacios; `409` si existe factura vigente o si no está `confirmada`; `200` con auditoría, conservación del historial y liberación inmediata de fechas. | Confirmé el rechazo `422` en motivo vacío, el `409` con factura vigente y que al cancelar se conserva el historial y la habitación `102` vuelve a quedar disponible y reservable. |
| **RF-RES-05.** Registrar `check-in` y `check-out` verificando huéspedes vinculados y transiciones de estado. | `409` en `check-in` sin huéspedes o `check-out` desde `confirmada`; con ≥ 1 huésped pasa a `en_curso`, bloquea cancelación y mantenimiento, y el `check-out` la deja `finalizada` en solo lectura. | Comprobé cada transición y restricción en PostgreSQL, incluyendo el bloqueo `409` de nuevas operaciones sobre una reserva `finalizada`. |

## Uso de IA

### Análisis inicial y puesta en marcha local

- **Herramienta y alcance.** Antigravity (asistente de IA). Análisis de la estructura del repositorio, revisión de la SRS, la SDD y el plan de reparto de tareas, y configuración de mi entorno local con Python 3.14 y PostgreSQL.
- **Prompt utilizado.** «Analiza todo este proyecto, incluidos los documentos en `docs/` donde está repartido el trabajo del Grupo 7, identifica qué módulos ya están implementados y qué corresponde a mi bloque `BE-03`. Vamos poco a poco con `BE-03`: primero verifiquemos que la implementación actual funcione correctamente en mi entorno local con Python, PostgreSQL, Swagger y las pruebas existentes antes de comenzar a programar.»
- **Respuesta obtenida.** Diagnóstico del reparto `BE-01`–`BE-11` y de los contratos reutilizables de `app/configuracion/`, creación del entorno virtual `.venv` con `py -3.14`, instalación de dependencias de `requirements-dev.txt` y guía para levantar PostgreSQL y ejecutar las 10 pruebas base.
- **Revisión crítica (68 palabras).** Contrasté el diagnóstico con la SRS T02.01, la SDD T02.02 y los archivos del repositorio, comprobando que los perfiles, las excepciones globales y las migraciones `0001` y `0002` coincidían con lo indicado. Además, detecté que en mi equipo `python` apuntaba a 3.11 mientras el proyecto exige 3.14, por lo que creé `.venv` con `py -3.14` y comprobé que las 10 pruebas iniciales pasaran sobre PostgreSQL.

### Implementación de `RF-RES-02` (catálogo y estado operativo)

- **Herramienta y alcance.** Antigravity (asistente de IA). Creación de la rama `feature/be-03-habitaciones`, implementación en capas del módulo `app/habitaciones/`, migración Alembic `0003` y pruebas en `tests/test_habitaciones.py`.
- **Prompt utilizado.** «Crea la rama `feature/be-03-habitaciones` desde `main` e implementa el Paso 1 de `BE-03` correspondiente a `RF-RES-02` (catálogo de habitaciones y estado operativo) bajo `/api/v1/habitaciones`. Sigue la misma arquitectura por capas de `app/configuracion/` (`model`, `schema`, `repository`, `service`, `controller`), agrega la migración Alembic `0003` encadenada a `0002`, protege el alta y el cambio de estado para el perfil `administrador`, incluye validaciones y mensajes de error en español, y prepara el bloqueo por reservas vigentes para integrarlo con `BE-04`, junto con sus pruebas automatizadas.»
- **Respuesta obtenida.** Creación de `app/habitaciones/` con todas las capas, migración `0003_habitaciones.py`, registro en `migrations/env.py` y `app/main.py`, mensajes de validación en español y pruebas de OpenAPI e integración contra PostgreSQL en `tests/test_habitaciones.py`.
- **Fragmento de referencia.** `cambiar_estado_habitacion()` en [app/habitaciones/service.py](../../app/habitaciones/service.py).

```python
def cambiar_estado_habitacion(db: Session, habitacion_id: int, estado_operativo: str) -> Habitacion:
    habitacion = repository.bloquear_habitacion(db, habitacion_id)
    if habitacion is None:
        raise RecursoInexistente("La habitación indicada no existe.")

    if estado_operativo in (MANTENIMIENTO, FUERA_DE_SERVICIO):
        conflictos = consultar_reservas_vigentes_en_conflicto(db, habitacion.id, fecha_actual_hotel(db))
        if conflictos:
            codigos = ", ".join(conflictos)
            raise Conflicto(
                f"No se puede cambiar el estado de la habitación {habitacion.numero} "
                f"porque tiene reservas vigentes en conflicto: {codigos}."
            )

    habitacion.estado_operativo = estado_operativo
    db.commit()
    return habitacion
```

- **Revisión crítica (88 palabras).** Revisé el fragmento y comprobé que respeta la arquitectura en capas: el controlador exige perfil administrador, el servicio aplica las reglas y bloquea la fila mediante el repositorio antes de cambiar el estado. Verifiqué validaciones de número único, capacidad y tarifa mayores a cero, y errores en español (`404`, `409`, `422`). Al correr las pruebas en PostgreSQL detecté un `TypeError` en `tests/test_habitaciones.py` al pasar `numero` duplicado en el caso de carácter nulo; lo corregí construyendo el diccionario antes de sobrescribirlo y pasaron las 14 pruebas.

### Implementación de `RF-RES-01` (consulta de disponibilidad)

- **Herramienta y alcance.** Antigravity (asistente de IA). Implementación de la consulta de disponibilidad con horarios del hotel (`BE-02`), filtros opcionales, regla de solapamiento `[entrada, salida)` y pruebas automatizadas en PostgreSQL.
- **Prompt utilizado.** «Guarda el commit de `RF-RES-02` en `feature/be-03-habitaciones` y continúa con el Paso 2 de `BE-03` para implementar `RF-RES-01` (`GET /api/v1/habitaciones/disponibilidad`). Debe exigir los parámetros del hotel de `BE-02` (`RF-CON-07`) para la zona horaria y los horarios de entrada/salida, validar que la fecha de entrada no sea anterior a hoy y que la salida sea posterior a la entrada, permitir filtros opcionales de `tipo` y `capacidad_minima`, excluir habitaciones en mantenimiento o fuera de servicio, aplicar la regla de solapamiento `[entrada, salida)` dejando listo el enlace con `BE-04`, y devolver el mensaje de la SRS cuando no haya disponibilidad, acompañado de sus pruebas automatizadas.»
- **Respuesta obtenida.** Endpoint `GET /api/v1/habitaciones/disponibilidad` documentado en Swagger, excepción de dominio `DatosInvalidos` mapeada a `422` en `app/main.py`, consulta filtrada en `app/habitaciones/repository.py`, función `hay_solapamiento_fechas()` en `app/habitaciones/service.py` y 3 nuevas pruebas en `tests/test_habitaciones.py` (17 en total).
- **Fragmento de referencia.** `hay_solapamiento_fechas()` y `consultar_disponibilidad()` en [app/habitaciones/service.py](../../app/habitaciones/service.py).

```python
def hay_solapamiento_fechas(
    entrada_existente: date,
    salida_existente: date,
    entrada_solicitada: date,
    salida_solicitada: date,
) -> bool:
    return entrada_existente < salida_solicitada and salida_existente > entrada_solicitada
```

- **Revisión crítica (91 palabras).** Comprobé que el servicio mantiene la separación de capas sin importar clases HTTP de FastAPI: valida las fechas según la zona horaria configurada en `BE-02` y lanza `DatosInvalidos`, traducido a `422` en `app/main.py`. Verifiqué que el controlador declare `/disponibilidad` antes de `/{habitacion_id}` para evitar colisiones de ruta, que el repositorio filtre habitaciones habilitadas por tipo y capacidad mínima, y que el servicio aplique `[entrada, salida)` listo para `BE-04`. Lo validé ejecutando las 17 pruebas automatizadas en PostgreSQL, incluido el caso 10–12 frente a 12–14 y 11–13.

### Implementación de `RF-RES-03` (creación, consulta y concurrencia de reservas)

- **Herramienta y alcance.** Antigravity (asistente de IA). Creación de la rama `feature/be-04-reservas`, migración Alembic `0004`, módulo `app/reservas/` para `RF-RES-03`, conexión real con `BE-03` y pruebas de concurrencia en `tests/test_reservas.py`.
- **Prompt utilizado.** «Sincroniza `main` tras el merge de `BE-03`, crea la rama `feature/be-04-reservas` e implementa el Paso 1 de `BE-04` (`RF-RES-03`: creación y consulta de reservas bajo `/api/v1/reservas`). Agrega la migración `0004` con la tabla `reserva` y la secuencia de códigos `RES-XXXX`, aplica bloqueo por fila `FOR UPDATE` sobre la habitación dentro de la misma transacción para evitar doble asignación simultánea, conecta las consultas reales de `BE-03` con la tabla `reserva`, deja el gancho de validación del cliente titular listo para `BE-05` sin crear tablas ajenas y agrega pruebas de concurrencia e integración sobre PostgreSQL.»
- **Respuesta obtenida.** Migración `0004_reservas.py`, módulo `app/reservas/` (`model`, `schema`, `repository`, `service`, `controller`), integración real en `app/habitaciones/service.py` y pruebas en `tests/test_reservas.py` incluyendo solicitudes simultáneas con `asyncio.gather`.
- **Fragmento de referencia.** `crear_reserva()` en [app/reservas/service.py](../../app/reservas/service.py).

```python
    habitacion = habitaciones_repository.bloquear_habitacion(db, datos.habitacion_id)
    if habitacion is None:
        raise RecursoInexistente("La habitación indicada no existe.")
    if not habitacion.es_reservable():
        raise Conflicto(f"La habitación {habitacion.numero} no está habilitada para reservas.")

    conflicto = repository.buscar_solapamiento_vigente(
        db, habitacion.id, datos.fecha_entrada, datos.fecha_salida
    )
    if conflicto is not None:
        raise Conflicto(
            f"La habitación {habitacion.numero} ya tiene una reserva vigente en las fechas seleccionadas "
            f"({conflicto.codigo_reserva})."
        )
```

- **Revisión crítica (83 palabras).** Revisé `crear_reserva()` y verifiqué que respeta la arquitectura en capas: el controlador limita el alta a `recepcionista`, el servicio valida fechas y bloquea la habitación mediante `bloquear_habitacion()` (`FOR UPDATE`) antes de comprobar solapamientos y guardar en la misma transacción. Al ejecutar las 22 pruebas en PostgreSQL comprobé el rechazo concurrente (`[201, 409]`), pero detecté que `POST` devolvía `fecha_registro` en UTC (`Z`) y `GET` con offset local (`-05:00`); lo corregí normalizando las fechas a UTC en `ReservaPublica`.

### Implementación de `RF-RES-04` y `RF-RES-05` (cancelación y estados de estadía)

- **Herramienta y alcance.** Antigravity (asistente de IA). Endpoints de cancelación, check-in y check-out, reglas de transición de estado, puntos de integración con `BE-06` y `BE-07` y pruebas en PostgreSQL.
- **Prompt utilizado.** «Guarda el commit de `RF-RES-03` en `feature/be-04-reservas` y continúa con `RF-RES-04` (cancelación de reservas confirmadas con motivo obligatorio, auditoría, liberación de fechas y verificación de factura vigente para `BE-07`) y `RF-RES-05` (check-in exigiendo al menos un huésped vinculado para `BE-06` y check-out desde estado en curso hacia finalizada en solo lectura), respetando los perfiles de la SRS y añadiendo las pruebas de integración sobre PostgreSQL.»
- **Respuesta obtenida.** Rutas `POST /api/v1/reservas/{reserva_id}/cancelar`, `/check-in` y `/check-out`, funciones de servicio con bloqueo `FOR UPDATE` sobre la reserva, validaciones en español y pruebas completas de ciclo de vida en `tests/test_reservas.py` (24 pruebas en total).
- **Fragmento de referencia.** `cancelar_reserva()` en [app/reservas/service.py](../../app/reservas/service.py).

```python
def cancelar_reserva(db: Session, reserva_id: int, motivo: str, usuario: Usuario) -> Reserva:
    reserva = repository.bloquear_reserva(db, reserva_id)
    if reserva is None:
        raise RecursoInexistente("La reserva indicada no existe.")
    if reserva.estado != CONFIRMADA:
        raise Conflicto("Solo se puede cancelar una reserva en estado confirmada.")
    if tiene_factura_vigente(db, reserva.id):
        raise Conflicto("No se puede cancelar la reserva porque tiene una factura emitida vigente.")

    reserva.estado = CANCELADA
    reserva.motivo_cancelacion = motivo
    reserva.usuario_cancelacion_id = usuario.id
    reserva.fecha_cancelacion = datetime.now(UTC)
    db.commit()
    return reserva
```

- **Revisión crítica (86 palabras).** Verifiqué que el controlador separa permisos (`recepcionista` y `administrador` para cancelar; solo `recepcionista` para check-in y check-out) y que el servicio bloquea la reserva antes de validar transiciones de estado, factura vigente (`BE-07`) y huésped vinculado (`BE-06`). Al probar en PostgreSQL detecté que `CancelacionReserva` aceptaba un motivo con solo espacios (`"   "`) devolviendo `200` por el orden entre `BeforeValidator` y `StringConstraints`; lo corregí pasando `validar_texto_postgres` a `AfterValidator` tras `StringConstraints` y pasaron las 24 pruebas.
