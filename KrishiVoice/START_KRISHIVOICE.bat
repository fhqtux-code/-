@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title KrishiVoice - Launcher
color 0A

echo.
echo  ======================================================
echo             KRISHIVOICE - project PORTAL
echo  ======================================================
echo.

if not exist "backend\main.py" (
  echo [ERROR] backend\main.py was not found.
  echo Please extract this BAT file beside the backend folder.
  pause
  exit /b 1
)

where py >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python launcher was not found.
  echo Install Python 3.10 or newer and enable Add Python to PATH.
  echo Then run this file again.
  pause
  exit /b 1
)

if not exist "backend\.venv\Scripts\python.exe" (
  echo [1/4] Creating Python environment...
  py -3 -m venv "backend\.venv"
  if errorlevel 1 goto :fail
)

echo [2/4] Installing / checking required packages...
"backend\.venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :fail
"backend\.venv\Scripts\python.exe" -m pip install -r "backend\requirements.txt"
if errorlevel 1 goto :fail

if not exist "backend\.env" (
  if exist "backend\.env.example" (
    copy "backend\.env.example" "backend\.env" >nul
  ) else (
    >"backend\.env" echo GNANI_API_KEY=paste_your_key_here
  )
)

echo.
echo [3/4] Opening your private API-key settings...
echo Paste your Gnani API key after the equals sign in GNANI_API_KEY=...
echo Save and close Notepad. Do not share this file or your key.
start /wait notepad "backend\.env"

echo.
echo [4/4] Starting KrishiVoice...
echo Your browser will open at http://127.0.0.1:8000
echo Keep this black window open while using KrishiVoice.
echo Press CTRL+C here to stop the server.
echo.
start "KrishiVoice Browser" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8000"
cd /d "%~dp0backend"
".venv\Scripts\python.exe" -m uvicorn main:app --host 127.0.0.1 --port 8000
if errorlevel 1 goto :fail
exit /b 0

:fail
echo.
echo [ERROR] Setup or startup failed. Read the error above.
echo Check that Python 3.10+ is installed and that internet is available for package installation.
pause
exit /b 1
