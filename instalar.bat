@echo off
echo ========================================================
echo INSTALADOR DEL BOT DE LUNAS POLARIZADAS
echo ========================================================
echo.
echo Creando entorno virtual de Python...
python -m venv venv

echo.
echo Instalando dependencias necesarias...
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install -r requirements.txt

echo.
echo Instalando el navegador para la automatizacion...
.\venv\Scripts\playwright.exe install chromium

echo.
echo ========================================================
echo INSTALACION COMPLETADA EXITOSAMENTE
echo ========================================================
echo Para iniciar el bot, abre una terminal en esta carpeta y ejecuta:
echo .\venv\Scripts\python.exe main.py
echo.
pause
