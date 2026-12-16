@echo off
setlocal
pushd "%~dp0" || exit /b 1

if not defined DATABASE_URL (
    echo Define DATABASE_URL para conectarte a PostgreSQL. Consulta el README.
    popd
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto fin
)

set "PYTHON_LOCAL=.venv\Scripts\python.exe"
"%PYTHON_LOCAL%" -m pip install --disable-pip-version-check -r requirements.txt || goto fin
"%PYTHON_LOCAL%" -m alembic upgrade head || goto fin
"%PYTHON_LOCAL%" -m uvicorn app.main:app --reload

:fin
set "RESULTADO=%ERRORLEVEL%"
popd
exit /b %RESULTADO%
