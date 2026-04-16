@echo off
setlocal

set ROOT=%~dp0

echo Starting backend...
start "PKM Backend" cmd /k ""%ROOT%start_backend.bat""

echo Starting frontend...
start "PKM Frontend" cmd /k "cd /d "%ROOT%frontend" && npm run dev"

echo.
echo Done. Backend and frontend are launching in separate windows.
echo Frontend: http://localhost:5173
echo Backend : http://127.0.0.1:8001

