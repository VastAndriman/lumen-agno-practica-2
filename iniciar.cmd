@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Falta el entorno de Python del proyecto.
  pause
  exit /b 1
)
echo Abre http://127.0.0.1:7777 en tu navegador cuando aparezca Uvicorn running.
".venv\Scripts\python.exe" app.py
pause
