@echo off
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py

if exist ".venv\Scripts\pythonw.exe" goto deps

echo Creando entorno virtual (solo la primera vez)...
%PY% -m venv .venv
if errorlevel 1 goto nopython

:deps
if exist ".venv\.deps3" goto launch
echo Instalando dependencias...
".venv\Scripts\python.exe" -m pip install --quiet -r requirements.txt
if errorlevel 1 goto nopip
echo ok> ".venv\.deps3"

:launch
start "" ".venv\Scripts\pythonw.exe" gui.py
exit /b 0

:nopython
echo.
echo No se pudo crear el entorno. Instala Python desde https://www.python.org/downloads/
echo y marca la casilla "Add python.exe to PATH" durante la instalacion.
pause
exit /b 1

:nopip
echo.
echo No se pudieron instalar las dependencias. Revisa tu conexion a internet e intenta de nuevo.
pause
exit /b 1
