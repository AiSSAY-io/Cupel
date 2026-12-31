@echo off
rem Cupel - double-click to start. Nothing to type.
if not exist "%~dp0cupel\Start Cupel.bat" (
  echo.
  echo   This was started from inside the zip, and the rest of Cupel is still packed in it.
  echo.
  echo     1. Close this window.
  echo     2. Right-click the file you downloaded and choose "Extract All".
  echo     3. Open the folder it makes, and double-click "Start Cupel" there.
  echo.
  if "%CUPEL_START_NO_OPEN%"=="" pause
  exit /b 1
)
cd /d "%~dp0cupel"
call "Start Cupel.bat" %*
