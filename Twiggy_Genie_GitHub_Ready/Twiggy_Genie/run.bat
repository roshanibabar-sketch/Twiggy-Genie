@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  py -3.12 -m venv .venv 2>nul || python -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo Python was not found. Install Python 3.12 from python.org and tick "Add to PATH".
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import mcp.server.mcpserver, uvicorn, starlette, jwt, httpx2" 2>nul
if errorlevel 1 (
  echo Installing dependencies, this needs internet the first time...
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo Installation failed. See the messages above.
    pause
    exit /b 1
  )
)
set OPEN_BROWSER=1
echo.
echo   Open http://127.0.0.1:8000   (press Ctrl+C to stop)
echo.
".venv\Scripts\python.exe" -m app.main
pause
