# Avances de Angélica Panamá

Tarea T02.03 · Grupo 7

## Implementación

| Avance | Resultado | Commit |
| --- | --- | --- |
| **BE-05 · Gestión de clientes (`RF-CLI-01`, `RF-CLI-02`, `RF-CLI-04`)** | Implementé el módulo `app/clientes/` en capas (`model`, `schema`, `repository`, `service`, `controller`) con CRUD base de clientes, validación de campos y restricción de unicidad por `tipo_documento` y `numero_documento` (`uq_cliente_doc`), utilizando la dependencia local `get_db` desde `request.app.state.session_factory` y registrando el router en `app/main.py`. | `b0fc5a4` |
| **BE-06 · Registro de huéspedes (`RF-CLI-03`)** | Implementé el módulo `app/huespedes/` en capas (`model`, `schema`, `repository`, `service`, `controller`) para la vinculación y consulta de huéspedes asociados a una reserva y opcionalmente a un cliente titular (`cliente_id`), respetando el patrón del repositorio e integrándolo en `app/main.py`. | `b0fc5a4` |
| **Migración Alembic `0005` y pruebas base** | Implementé la migración `migrations/versions/0005_clientes_huespedes.py`, creando las tablas `clientes` y `huespedes_reserva` con sus llaves foráneas (`reserva.id` con `ON DELETE CASCADE` y `clientes.id`), encadenada correctamente a la revisión `0004` (`0004_reservas.py`), junto con la prueba automatizada en `tests/test_clientes_huespedes.py`. | `b0fc5a4` |
| **Documentación de avance y validación local** | Registré el progreso inicial de los bloques `BE-05` y `BE-06` y validé el arranque del entorno local con PostgreSQL 18 y Alembic. | `7d0ac5e` |

## Historial de Git (rama y commits)

El trabajo se desarrolló y consolidó en la rama **`feature/be-05-06-clientes-huespedes`**, creada desde `main` (`e0d5c3c`).

| Commit | Mensaje | Archivos principales |
| --- | --- | --- |
| `b0fc5a4` | `feat(BE-05-06): modulos clientes y huespedes, migracion y pruebas` | `app/clientes/*`, `app/huespedes/*`, `app/main.py`, `migrations/versions/0005_clientes_huespedes.py`, `tests/test_clientes_huespedes.py` (15 archivos, 352 inserciones). |
| `7d0ac5e` | `docs(BE-05-06): registrar avance de clientes y huespedes` | `docs/avances/angelica-panama.md`. |

Comandos ejecutados para consolidar y subir los cambios:

```powershell
# Commit 1: implementación de BE-05, BE-06, migración y pruebas
git add app/clientes/ app/huespedes/ app/main.py migrations/versions/0005_clientes_huespedes.py tests/test_clientes_huespedes.py
git commit -m "feat(BE-05-06): modulos clientes y huespedes, migracion y pruebas"
git push -u origin feature/be-05-06-clientes-huespedes

# Commit 2: registro del documento de avance
git add docs/avances/angelica-panama.md
git commit -m "docs(BE-05-06): registrar avance de clientes y huespedes"
git push
```

## Pruebas y validación

Se incorporó la prueba automatizada `tests/test_clientes_huespedes.py` para los módulos de clientes y huéspedes.

| Módulo y validación | Resultado esperado | Evidencia |
| --- | --- | --- |
| **BE-05.** Gestión de clientes. | Permitir el registro y consulta de clientes, validar los campos y evitar documentos duplicados mediante la restricción `uq_cliente_doc`. | Se implementó la lógica correspondiente en las capas del módulo `app/clientes/` y se incorporó su prueba automatizada. |
| **BE-06.** Registro de huéspedes. | Permitir la vinculación y consulta de huéspedes asociados a una reserva, con posibilidad de relacionarlos con un cliente titular. | Se implementó la lógica en `app/huespedes/` y se incorporó su prueba automatizada. |
| **Migración `0005`.** Creación de tablas. | Crear correctamente las tablas `clientes` y `huespedes_reserva`, conservando las relaciones con las tablas existentes. | Se implementó la migración y se encadenó a la revisión `0004`. |
| **Entorno local.** PostgreSQL y Alembic. | Comprobar que el entorno de desarrollo permita iniciar la aplicación y gestionar las migraciones. | Se validó el arranque del entorno local con PostgreSQL 18 y Alembic. |

## Revisión Crítica
Revisé el código y las migraciones de BE-05 y BE-06 comprobando que los módulos respeten la estructura en capas y usen get_db local desde request.app.state.session_factory sin acoplarse a conexiones globales. Detecté y corregí dos desajustes en 0005_clientes_huespedes.py: encadenar down_revision a "0004" (coincidiendo con 0004_reservas.py) y apuntar la llave foránea de reserva_id a reserva.id en singular con ON DELETE CASCADE, además de mantener uq_cliente_doc en clientes. Tras restaurar scram-sha-256 en PostgreSQL 18, alembic upgrade head y las 25 pruebas pasaron sin errores.

## Uso de IA

### Revisión de arquitectura y organización del código

- **Herramienta y alcance.** Asistente de IA. Apoyo para comprender la organización del proyecto, revisar la arquitectura por capas y mantener la coherencia entre los módulos de clientes y huéspedes.
- **Prompt utilizado.** «Revisa la estructura del proyecto y explícame cómo se organiza la arquitectura por capas en los módulos existentes. Necesito implementar los módulos de clientes y huéspedes siguiendo el mismo patrón de `model`, `schema`, `repository`, `service` y `controller`. Indícame qué responsabilidades debe tener cada capa y qué aspectos debo tener en cuenta para mantener la consistencia del código».
- **Respuesta obtenida.** Orientación sobre la separación de responsabilidades entre las capas, la organización de los archivos y la relación entre los componentes de los módulos.
- **Revisión crítica.** Utilicé las recomendaciones como referencia para organizar los módulos `app/clientes/` y `app/huespedes/`. Contrasté la estructura sugerida con los módulos existentes del proyecto para conservar el patrón arquitectónico y evitar introducir una organización diferente. La implementación final se mantuvo distribuida en las cinco capas correspondientes.

### Revisión de validaciones y limpieza de código

- **Herramienta y alcance.** Asistente de IA. Revisión de legibilidad, validaciones y posibles inconsistencias en el código de los módulos de clientes y huéspedes.
- **Prompt utilizado.** «Revisa el siguiente código Python y ayúdame a identificar posibles duplicaciones, validaciones innecesarias o problemas de legibilidad. No cambies la lógica de negocio ni la arquitectura del proyecto. Sugiere mejoras para que el código sea más limpio, consistente y fácil de mantener, respetando el patrón utilizado en los demás módulos».
- **Respuesta obtenida.** Sugerencias para mejorar la organización de las funciones, mantener consistentes las validaciones y evitar duplicaciones innecesarias en las distintas capas.
- **Revisión crítica.** Revisé las sugerencias considerando los requerimientos de `BE-05` y `BE-06`. Presté especial atención a conservar la validación de unicidad de los documentos de identidad, las relaciones entre clientes, huéspedes y reservas, y el manejo de las dependencias de base de datos. Se priorizó mantener el comportamiento esperado del sistema sobre aplicar cambios únicamente estéticos.

### Apoyo en la revisión de migraciones y relaciones de base de datos

- **Herramienta y alcance.** Asistente de IA. Apoyo para comprender las relaciones entre las tablas nuevas y las tablas existentes, así como la secuencia de migraciones de Alembic.
- **Prompt utilizado.** «Ayúdame a revisar esta migración de Alembic que crea las tablas `clientes` y `huespedes_reserva`. Verifica que las claves foráneas, las relaciones entre tablas y las opciones `ON DELETE` sean coherentes con el modelo existente. Comprueba también que la migración esté correctamente encadenada a la revisión anterior `0004`, sin modificar migraciones previas».
- **Respuesta obtenida.** Orientación para revisar las claves foráneas, las relaciones entre las entidades y la dependencia de la migración `0005` respecto a la revisión anterior.
- **Revisión crítica.** Contrasté las recomendaciones con los modelos y las migraciones existentes del proyecto. Se mantuvo la relación de los huéspedes con las reservas y la vinculación opcional con clientes titulares, así como la eliminación en cascada de huéspedes cuando se elimina una reserva. La migración se conservó encadenada a `0004_reservas.py`.

---

**Nota:** La IA se utilizó como herramienta de apoyo para revisión y orientación técnica. Las decisiones de implementación, integración y organización final del código fueron revisadas considerando los requerimientos asignados al bloque `BE-05` y `BE-06`.