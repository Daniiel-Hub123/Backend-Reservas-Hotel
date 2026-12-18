# Avances de Xavier Siguachi

Tarea T02.03 · Grupo 7

## Implementación

| Avance | Resultado | Commit |
| --- | --- | --- |
| **BE-03 · Catálogo de habitaciones (`RF-RES-02`)** | Implementé la migración `0003` (`habitacion`), el modelo, los esquemas, el repositorio, el servicio y el controlador bajo `/api/v1/habitaciones` (alta, consulta y cambio de estado operativo protegidos para `administrador`), mensajes de validación en español y pruebas en PostgreSQL. | `a783d5e` |
| **BE-03 · Disponibilidad (`RF-RES-01`)** | Implementé la ruta `GET /api/v1/habitaciones/disponibilidad` con filtros opcionales de `tipo` y `capacidad_minima`, integración con `parametros_hotel` (`RF-CON-07`), exclusión de habitaciones no habilitadas, regla de solapamiento `[entrada, salida)` preparada para `BE-04` y pruebas automatizadas. | `3e90710` |

## Pruebas verificadas

Ejecuté las **17 pruebas automatizadas** con `unittest` sobre mi instalación local de PostgreSQL (`Ran 17 tests in 9.176s · OK`), cubriendo `app/sistema`, `app/configuracion` (`BE-01`/`BE-02`) y `app/habitaciones` (`BE-03`), además de comprobar el arranque en Swagger (`GET /salud` `200`, caducidad de sesión `401` tras 15 minutos). [Pruebas de habitaciones](../../tests/test_habitaciones.py)

| Módulo y prueba | Resultado esperado | Resultado obtenido |
| --- | --- | --- |
| **RF-RES-02.** Registrar habitación `204` (Doble, capacidad `2`, tarifa `65.00`, habilitada) como `administrador` y repetir el número. | `201` al crear, `200` al consultar (también desde `recepcionista`), `403` si un `recepcionista` intenta crear y `409` al duplicar el número. | Confirmé en PostgreSQL que creó la `204`, rechazó el duplicado (`102A`) con `409` y validó los permisos (`401`/`403`). |
| **RF-RES-02.** Enviar datos inválidos (`capacidad_maxima <= 0`, `tarifa_noche <= 0` o más de 2 decimales, estado inválido o carácter nulo). | `422` con mensaje claro en español indicando cómo corregir el campo. | Comprobé que todos los casos devolvieron `422` con los mensajes esperados en español. |
| **RF-RES-02.** Cambiar estado operativo a `mantenimiento` o `fuera_de_servicio` sin y con reservas vigentes en conflicto. | `200` cuando no hay conflictos; `409` indicando las reservas en conflicto y conservando el estado `habilitada` si existen reservas vigentes. | Confirmé que bloqueó el cambio con `409` listando `RES-0001, RES-0002` y permitió las transiciones válidas sin conflictos. |
| **RF-RES-01.** Consultar disponibilidad sin parámetros del hotel y con fechas inválidas (pasadas o `fecha_salida <= fecha_entrada`). | `404` sin parámetros configurados (`RF-CON-07`); `422` con fechas inválidas o `capacidad_minima <= 0`; acceso permitido a `administrador`, `recepcionista` y `contabilidad`. | Verifiqué `404` antes de configurar `BE-02`, `422` en fechas/filtros inválidos y `200` con los tres perfiles. |
| **RF-RES-01.** Consultar disponibilidad filtrando estado, `tipo`, `capacidad_minima` y solapamiento de reserva del 10 al 12. | Excluye `mantenimiento` y `fuera_de_servicio`. Con reserva del 10 al 12, deja libre del 12 al 14 y excluye del 11 al 13. Si no hay resultados, devuelve `"No existen habitaciones disponibles para las fechas seleccionadas"`. | Confirmé que la `204` apareció del 12 al 14, quedó excluida del 11 al 13, respetó los filtros y mostró el mensaje exacto sin resultados. |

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
