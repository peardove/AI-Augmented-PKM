@echo off
setlocal

cd /d "%~dp0backend"

echo [1/2] Checking port 8001...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8001" ^| findstr "LISTENING"') do (
  echo Found process %%a on 8001, stopping...
  taskkill /PID %%a /F >nul 2>&1
)

echo [2/2] Starting backend on http://127.0.0.1:8001 ...
call ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --port 8001

