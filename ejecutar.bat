@echo off
cd /d "%~dp0"
set "VPY=.venv\Scripts\python.exe"

if not exist "%VPY%" goto crear
"%VPY%" -c "import sys; sys.exit(not (3,10) <= sys.version_info[:2] <= (3,14))" && goto instalar
echo El entorno .venv usa una version de Python no compatible. Se vuelve a crear.
rmdir /s /q .venv

:crear
set "VER="
for %%V in (3.13 3.12 3.14 3.11 3.10) do (
    py -%%V -c "pass" >nul 2>&1 && (set "VER=%%V" & goto hallado)
)
goto sinpython

:hallado
echo Creando entorno con Python %VER% ...
py -%VER% -m venv .venv || goto error

:instalar
"%VPY%" -c "import kivy, bleak, serial" >nul 2>&1 && goto ejecutar
echo Instalando dependencias (la primera vez puede tardar unos minutos) ...
"%VPY%" -m pip install --only-binary=kivy -r requirements.txt || goto error

:ejecutar
"%VPY%" main.py > salida.txt 2>&1
type salida.txt
echo.
echo Este texto quedo guardado en salida.txt
pause
exit /b

:sinpython
echo No se encontro Python 3.10 a 3.14. Kivy todavia no funciona con Python 3.15.
echo Instale Python 3.13 desde https://www.python.org/downloads/ y vuelva a abrir este archivo.
pause
exit /b 1

:error
echo.
echo Fallo la instalacion. Revise el mensaje de arriba y la conexion a internet.
pause
exit /b 1
