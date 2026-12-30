@echo off
rem AiSSAY Cupel - double-click to start on your phone. Nothing to type.
cd /d "%~dp0"
set PY=
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1 && set PY=py -3
if "%PY%"=="" python -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>&1 && set PY=python
if "%PY%"=="" (
  echo.
  echo   Cupel needs Python to run, and this computer does not have a new enough one yet.
  echo   Python is a free program from python.org. Cupel needs version 3.10 or newer.
  echo.
  echo     1. Go to https://www.python.org/downloads/
  echo     2. Press the Download button and open the file it gives you.
  echo     3. Follow its steps to the end.
  echo     4. Come back and double-click this again.
  echo.
  if not "%CUPEL_START_NO_OPEN%"=="" exit /b 1
  echo   Press any key to open that page now, or close this window.
  pause >nul
  start "" "https://www.python.org/downloads/"
  exit /b 1
)
%PY% cupel_start.py --phone %*
pause
