# Guía de Pruebas Unitarias · Tarea T02.04

**Grupo 7 · Ingeniería de Software**  
Esta guía explica en pasos simples cómo subir las pruebas unitarias de cada integrante directamente a la rama `main` en GitHub, sin conflictos y dejando evidencia trazable de los cinco integrantes.

> **Importante:** Las pruebas de `tests/unit/` **no necesitan PostgreSQL** (usan `unittest` y `unittest.mock`).

---

## Orden general en 3 pasos

1. **Daniel (listo primero):** sube a `main` la configuración de `Coverage.py`, el script de cobertura por métodos, esta guía y las pruebas de `sistema` y `configuracion`.
2. **Xavier, Angélica, José y Matías:** cada uno actualiza `main`, instala `coverage`, coloca/revisa su archivo en `tests/unit/`, ejecuta las pruebas y hace `commit` + `push` directo a `main` desde **su propia cuenta de GitHub**.
3. **Verificación final:** cuando los 5 aportes estén en `main`, todos pueden ejecutar la medición completa (≥ 60 % en métodos) y subir su PDF individual al AVAC (`T02_04_Grupo7_Apellido1Nombre1.pdf`).

---

## Reparto de archivos por integrante

| Integrante | Archivo(s) en `tests/unit/` | Requisitos SRS |
| :--- | :--- | :--- |
| **Daniel Barros** *(ya en `main`)* | `__init__.py`, `test_unit_sistema_core.py`, `test_unit_configuracion.py` + `Coverage.py` | `RF-CON-01..07`, `RNF-01`, `RNF-03` |
| **Xavier Siguachi** | `test_unit_habitaciones.py`, `test_unit_reservas.py` | `RF-RES-01..05` |
| **Angélica Panamá** | `test_unit_clientes_huespedes.py` | `RF-CLI-01..04` |
| **José Ayala** | `test_unit_facturacion.py` | `RF-FAC-01..05` |
| **Matías Sinchi** | `test_unit_movimientos.py`, `test_unit_reportes.py` | `RF-MOV-01..03`, `RF-REP-01..03` |

---

## Paso previo para cada compañero (hacer una sola vez)

1. Verifica que tu Git tenga el **correo de tu cuenta de GitHub** (para que el commit aparezca a tu nombre):
   ```powershell
   git config user.name
   git config user.email
   ```
2. Actualiza `main` e instala `coverage` en tu entorno virtual:
   ```powershell
   git checkout main
   git pull --ff-only origin main
   .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   ```

---

## Comandos exactos por integrante (directo en `main`)

*(Cada integrante trabaja con archivos distintos dentro de `tests/unit/`, por lo que no habrá conflictos. El comando `git pull --rebase origin main` antes de `git push` integra automáticamente si otro compañero subió justo antes).*

### A) Xavier Siguachi · Habitaciones y Reservas

Coloca/revisa `test_unit_habitaciones.py` y `test_unit_reservas.py` dentro de `tests/unit/`, y ejecuta:

```powershell
# 1. Probar tus pruebas unitarias sin PostgreSQL
.\.venv\Scripts\python.exe -m unittest tests\unit\test_unit_habitaciones.py tests\unit\test_unit_reservas.py -v

# 2. Subir a main con tu usuario de GitHub
git add tests/unit/test_unit_habitaciones.py tests/unit/test_unit_reservas.py
git commit -m "test(T02.04): pruebas unitarias de habitaciones y reservas (RF-RES-01-05)"
git pull --rebase origin main
git push origin main
```

### B) Angélica Panamá · Clientes y Huéspedes

Coloca/revisa `test_unit_clientes_huespedes.py` dentro de `tests/unit/`, y ejecuta:

```powershell
# 1. Probar tus pruebas unitarias sin PostgreSQL
.\.venv\Scripts\python.exe -m unittest tests\unit\test_unit_clientes_huespedes.py -v

# 2. Subir a main con tu usuario de GitHub
git add tests/unit/test_unit_clientes_huespedes.py
git commit -m "test(T02.04): pruebas unitarias de clientes y huespedes (RF-CLI-01-04)"
git pull --rebase origin main
git push origin main
```

### C) José Ayala · Facturación y Pagos

Coloca/revisa `test_unit_facturacion.py` dentro de `tests/unit/`, y ejecuta:

```powershell
# 1. Probar tus pruebas unitarias sin PostgreSQL
.\.venv\Scripts\python.exe -m unittest tests\unit\test_unit_facturacion.py -v

# 2. Subir a main con tu usuario de GitHub
git add tests/unit/test_unit_facturacion.py
git commit -m "test(T02.04): pruebas unitarias de facturacion y pagos (RF-FAC-01-05)"
git pull --rebase origin main
git push origin main
```

### D) Matías Sinchi · Movimientos y Reportes

Coloca/revisa `test_unit_movimientos.py` y `test_unit_reportes.py` dentro de `tests/unit/`, y ejecuta:

```powershell
# 1. Probar tus pruebas unitarias sin PostgreSQL
.\.venv\Scripts\python.exe -m unittest tests\unit\test_unit_movimientos.py tests\unit\test_unit_reportes.py -v

# 2. Subir a main con tu usuario de GitHub
git add tests/unit/test_unit_movimientos.py tests/unit/test_unit_reportes.py
git commit -m "test(T02.04): pruebas unitarias de movimientos y reportes (RF-MOV-01-03, RF-REP-01-03)"
git pull --rebase origin main
git push origin main
```

---

## Verificación final de cobertura (cuando estén los 5 aportes en `main`)

```powershell
git pull --ff-only origin main
.\.venv\Scripts\python.exe -m coverage run -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m coverage report
.\.venv\Scripts\python.exe -m coverage html
.\.venv\Scripts\python.exe -m coverage json -o coverage.json
.\.venv\Scripts\python.exe scripts\cobertura_metodos.py --json coverage.json --minimo 60
```

Resultado verificado final en `main` (sin PostgreSQL, tras integrar los cinco aportes):
- **Pruebas:** `Ran 99 tests` — **64 aprobadas**, **0 fallos** (35 de integración omitidas por no definir `HOTEL_TEST_DATABASE_URL`).
- **Cobertura de métodos:** **161 / 199 (80,90 %)** — supera el mínimo del 60 % en todos los módulos (`habitaciones`, `reservas`, `sistema` y `nucleo` al 100 %).
- **Cobertura Coverage.py:** **92,42 %** (`1626/1745` sentencias, `288/326` ramas; reporte visual en `htmlcov\index.html`).
- **Commits integrados en `main`:** Daniel (`da26da9`, `985621b`, `48770d7`), Angélica (`0792042`), Matías (`137c849`), José (`ecd24e3`) y Xavier (`5f6a478`).
- **Informe PDF de cierre:** [T02_04_Grupo7_BarrosDaniel.pdf](referencias/T02_04_Grupo7_BarrosDaniel.pdf).

---

## Si algo falla

| Problema | Solución |
| :--- | :--- |
| `No module named coverage` | Ejecuta `.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt`. |
| `git push` dice `rejected (fetch first)` | Otro compañero subió antes; ejecuta `git pull --rebase origin main` y vuelve a hacer `git push origin main`. |
| Mi nombre/foto no aparece en el commit en GitHub | Configura tu correo de GitHub con `git config user.email "tu_correo@ejemplo.com"` antes del commit. |
| Aparecen 35 pruebas `skipped` | Es normal sin PostgreSQL: son las pruebas de integración de T02.03. Las pruebas unitarias de `tests/unit/` se ejecutan todas y deben pasar en `OK`. |
