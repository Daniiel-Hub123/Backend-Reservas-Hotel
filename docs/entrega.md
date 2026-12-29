# Evidencias y entrega T02.03

La consigna T02.03 pide entregar el backend mediante un repositorio de código. El informe individual se prepara con la plantilla de la tarea. [Consigna y plantilla (Word)](referencias/T02_03_GrupoXX_Apellido1Nombre1.docx)

## Evidencia para la rúbrica

| Criterio | Evidencia que debe quedar al integrar |
| --- | --- |
| Repositorio documentado | README reproducible, requisitos de la SRS vinculados al plan, acuerdos de diseño y tareas con responsable. |
| Participación de todos | Enlaces a tareas y contribuciones de código por integrante. Registrar la relación entre cada cambio y su requisito. |
| Servicios funcionales con Swagger | Rutas de negocio operativas, esquemas y respuestas. Los resultados de las pruebas sirven como evidencia complementaria. |
| Uso y revisión de IA | Herramienta, prompt y respuesta por interacción utilizada. Identificar al menos un fragmento asistido y revisar en hasta 100 palabras su diseño por capas, validaciones, errores y correcciones. |

Usar el patrón `T02_03_Grupo7_Apellido1Nombre1.pdf` al exportar el informe de cada integrante. La carga en AVAC es individual. En el PDF debe constar el enlace al repositorio compartido, las conclusiones de 200 palabras y el anexo de IA.

## Avances por integrante

Cada integrante guarda un Markdown propio en [la carpeta de avances del backend](avances_backend/). Usa `nombre-apellido.md` y reúne en ese archivo la implementación, las pruebas manuales con el resultado esperado y observado, y el registro de IA.

Para documentar los siguientes usos, cada integrante registra herramienta, tarea, prompt exacto, respuesta usada o enlace al fragmento, revisión crítica y correcciones incorporadas. Si trabajó sin IA, consigna su declaración en el anexo.

## Cierre y entrega T02.04 · Pruebas unitarias y cobertura

La Tarea T02.04 mantiene la carga individual en AVAC con el patrón `T02_04_Grupo7_Apellido1Nombre1.pdf` y el repositorio compartido del Grupo 7. El [informe PDF de referencia](referencias/T02_04_Grupo7_BarrosDaniel.pdf) y la [guía de pruebas unitarias](Guia_Pruebas_Unitarias.md) consolidan los cuatro criterios de la rúbrica:

| Criterio T02.04 | Evidencia verificada en `main` |
| --- | --- |
| Aserciones significativas y casos relevantes | 55 pruebas unitarias aisladas en `tests/unit/` (trazadas a `RF-CON`, `RF-RES`, `RF-CLI`, `RF-FAC`, `RF-MOV`, `RF-REP`, `RNF-01`, `RNF-03`), con 64 aprobadas y 0 fallos sin PostgreSQL. |
| Participación trazable de todos | Commits propios de los cinco integrantes en `main`: Daniel (`da26da9`, `985621b`, `48770d7`), Angélica (`0792042`), Matías (`137c849`), José (`ecd24e3`) y Xavier (`5f6a478`). |
| Cobertura ≥ 60 % en métodos (`Coverage.py`) | **161/199 métodos cubiertos (`80,90 %`)** verificados con `.coveragerc` y `scripts/cobertura_metodos.py`, y **`92,42 %`** global en `Coverage.py`. |
| Uso responsable y revisión crítica de IA | Anexo con herramienta, prompt, respuesta y revisión crítica (≤ 100 palabras) por integrante, contrastando lógica real frente a cobertura aparente. |
