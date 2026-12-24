@echo off
cd /d "%~dp0"
title Nila server with practice payment
netstat -ano | findstr /r /c:":8090 .*LISTENING" >nul
if not errorlevel 1 (
  echo.
  echo The old server is still running. Close its window first,
  echo then double-click this file again.
  echo.
  pause
  exit /b 1
)
set DEMO_PAYMENT=yes
.venv\Scripts\python check_practice.py
if errorlevel 1 (
  pause
  exit /b 1
)
.venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8090
pause