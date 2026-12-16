# Evidencias y entrega T02.03

La consigna pide un repositorio con el backend y un PDF individual cargado en AVAC. El informe usa la plantilla T02.03, incluye el enlace del repositorio, las conclusiones de la tarea en 200 palabras y el anexo de uso de IA.

## Evidencia para la rúbrica

| Criterio | Evidencia que debe quedar al integrar |
| --- | --- |
| Repositorio documentado | README reproducible, requisitos de la SRS vinculados al plan, acuerdos de diseño y tareas con responsable. |
| Participación de todos | Enlaces a tareas y contribuciones de código por integrante. Registrar la relación entre cada cambio y su requisito. |
| Servicios funcionales con Swagger | Rutas de negocio operativas, esquemas, respuestas de error y ejemplos. Adjuntar resultados de las pruebas de los flujos principales. |
| Uso y revisión de IA | Herramienta, prompt y respuesta por interacción utilizada. Identificar al menos un fragmento asistido y revisar en hasta 100 palabras su diseño por capas, validaciones, errores y correcciones. |

Usar el patrón `T02_03_Grupo7_Apellido1Nombre1.pdf` al exportar el informe de cada integrante. El grupo incorporará el enlace del repositorio compartido cuando tenga su URL.

## Pruebas manuales de Daniel Barros

Daniel ejecutó estos casos en Swagger con su instalación local de PostgreSQL y confirmó los resultados. Las pruebas variaron permisos, datos de entrada y parámetros del hotel para comprobar los cambios guardados y las respuestas de error.

| Módulo y prueba | Resultado esperado | Resultado obtenido |
| --- | --- | --- |
| **BE-01.** Registrar un usuario y repetir el mismo envío. | `201` al crear la cuenta y `409` al repetir el nombre. | El primer envío devolvió `201` y el duplicado se rechazó con `409`. |
| **BE-01.** Cambiar el perfil, desactivar y reactivar la cuenta de prueba. | El perfil nuevo se aplica en la siguiente operación con el mismo token. El acceso devuelve `401` mientras la cuenta está inactiva y vuelve a funcionar al reactivarla. | Se reflejó el nuevo perfil. La cuenta inactiva perdió el acceso y pudo iniciar sesión al reactivarla. |
| **BE-02.** Crear, consultar y actualizar una cuenta contable. | `201` al crearla, `200` al consultar y actualizar, y `409` al repetir su código. | La cuenta apareció en el plan, el cambio de nombre quedó guardado y el código duplicado se rechazó. |
| **BE-02.** Guardar los parámetros y volver a enviarlos con un nombre distinto y la hora `25:00`. | `200` con datos válidos. El cambio inválido devuelve `422`, indica el formato `HH:MM` y conserva los valores anteriores. | Se guardaron los datos válidos. La hora inválida devolvió `422` y la consulta posterior conservó el nombre y la hora anteriores. |

Durante la revisión técnica también pasaron las 10 pruebas automatizadas con una instancia temporal de PostgreSQL. [Pruebas del repositorio](../tests)

## Registro inicial de IA

- **Herramienta y alcance.** OpenAI Codex, preparación del repositorio, plan y código inicial.
- **Prompt recibido.** «Revisa la SRS y la SDD listo para realizar la planificación de la tarea del archivo T02_03_GrupoXX_Apellido1Nombre1.docx, crea una carpeta para esto, sería de ya empezar un repositorio con lo necesario para ir repartiendo el backend».
- **Respuesta incorporada.** Base FastAPI con Swagger, Alembic y dos consultas de estado. El método `is_available()` es el fragmento generado para el anexo. [Código del repositorio de estado](../app/sistema/repository.py).
- **Revisión inicial del fragmento.** El repositorio ejecuta una consulta fija y atiende errores del controlador de base de datos. El servicio decide el estado y el controlador lo traduce a HTTP 200 o 503. En el avance de acceso, PostgreSQL se usa para desarrollo e integración. Las pruebas de salud verifican el 503 ante un fallo de conexión. La respuesta de error evita exponer detalles de la conexión.

## Uso de IA en BE-01

- **Herramienta y alcance.** OpenAI Codex, módulo de usuarios, perfiles y sesiones.
- **Prompt recibido.** «AH bueno, si ya en la SDD y la planificación me dicta que tengo que hacer con PostgreSql hagamoslo así entonces, luego le comunico a mis compañeros, ayudame con mi parte ya para subir el repo listo con mis avances».
- **Respuesta incorporada.** Migración de usuarios, perfiles y sesiones. Controlador, servicio y repositorio de acceso. Para el anexo, usar `registrar_usuario()` como fragmento de referencia. [Código del servicio](../app/configuracion/service.py).
- **Revisión inicial del fragmento.** El controlador exige perfil administrador, el servicio comprueba el perfil de destino y la base impone unicidad de usuario. Se incluye el manejo del conflicto tras revertir la transacción y se usa Argon2 para guardar la contraseña. Las respuestas de validación omiten los datos recibidos para proteger la contraseña. Daniel debe contrastar este fragmento con la SRS y registrar las correcciones que personalmente incorpore al revisar su entrega.

## Uso de IA en BE-02

- **Herramienta y alcance.** OpenAI Codex, plan de cuentas y parámetros generales.
- **Prompt recibido.** «Listo, sigamos con mi parte que falta, BE-02, con código sencillo.»
- **Respuesta incorporada.** Rutas del plan de cuentas, actualización conjunta de parámetros y funciones para proteger moneda y cuentas cuando Facturación y Movimientos guarden sus operaciones. [Código de Configuración](../app/configuracion/service.py)
- **Revisión inicial del fragmento.** `actualizar_parametros()` concentra las reglas de moneda y cuenta de hospedaje en el servicio. El controlador valida los formatos y el repositorio bloquea las filas que coordina el servicio. La comprobación de la cuenta ocurre antes de guardar cualquier valor. El registro del primer uso de cuentas y moneda comparte transacción con el servicio que lo llama. El equipo debe incorporar ese contrato al implementar cobros, gastos y facturas.

## Uso de IA en la verificación de BE-01 y BE-02

- **Herramienta y alcance.** OpenAI Codex. Revisión de los endpoints de ambos módulos, variación de parámetros para comprobar los formatos de los campos y verificación de respuestas ante errores de entrada.
- **Prompt recibido.** «Listo, ahora si ayudame a probar todo, necesito revisar el codigo y la funcionalidad antes de subir el repo».
- **Respuesta obtenida.** Codex probó los endpoints con PostgreSQL, sustituyó el mensaje genérico por indicaciones en español para corregir el campo y añadió comprobaciones de regresión. Este fragmento de `mensaje_validacion()` muestra la corrección para las horas. [Código del manejo de validación](../app/main.py)

```python
if campo in ("hora_entrada", "hora_salida"):
    return "Usa el formato HH:MM de 24 horas, por ejemplo 14:00."
```

**Revisión crítica.** La validación de formato se mantiene en el esquema de entrada. La capa HTTP indica cómo corregir el campo y omite el valor recibido para evitar devolver contraseñas. El servicio aplica las reglas del hotel, como exigir una cuenta de ingreso activa, antes de guardar. Se corrigió el mensaje genérico y se rechazaron los caracteres nulos en textos destinados a PostgreSQL. Daniel comprobó en Swagger que enviar `25:00` devuelve `422` y conserva los parámetros previos.

Para documentar los siguientes usos, cada integrante registra herramienta, tarea, prompt exacto, respuesta usada o enlace al fragmento, revisión crítica y correcciones incorporadas. Si trabajó sin IA, consigna su declaración en el anexo.
