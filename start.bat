@echo off
chcp 65001 > nul

echo ================================
echo PaperMind starting...
echo ================================

set "CURRENT_DIR=%~dp0"
set "CURRENT_DIR=%CURRENT_DIR:~0,-1%"

echo.
echo [1/2] Starting backend (port 8000)...
cd /d "%CURRENT_DIR%\backend"
start "PaperMind-Backend" cmd /k "cd /d %CURRENT_DIR%\backend && python main.py"

timeout /t 3 /nobreak > nul

echo.
echo [2/2] Starting frontend (port 5173)...
start "PaperMind-Frontend" cmd /k "cd /d %CURRENT_DIR%\frontend && npm run dev"

echo.
echo Opening browser...
timeout /t 5 /nobreak > nul

start http://localhost:5173

echo ================================
echo PaperMind is running!
echo ================================
exit