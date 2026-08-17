@echo off
cd /d "%~dp0"
set LOG_FILE=%~dp0frontend_detached.log
echo [%date% %time%] Starting frontend>> "%LOG_FILE%"
call npm.cmd run dev >> "%LOG_FILE%" 2>&1
echo [%date% %time%] Frontend exited with errorlevel %errorlevel%>> "%LOG_FILE%"
