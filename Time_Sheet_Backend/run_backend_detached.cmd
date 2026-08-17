@echo off
cd /d "%~dp0"
set LOG_FILE=%~dp0backend_detached.log
echo [%date% %time%] Starting backend>> "%LOG_FILE%"
"%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 >> "%LOG_FILE%" 2>&1
echo [%date% %time%] Backend exited with errorlevel %errorlevel%>> "%LOG_FILE%"
