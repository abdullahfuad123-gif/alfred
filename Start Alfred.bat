@echo off
rem ======================================================================
rem  Start Alfred  -  portable launcher (no install, no admin rights)
rem  Folder layout expected next to this file:
rem     Start Alfred.bat
rem     python\python.exe        (portable Python 3.13, x64)
rem     app\  engine\  data\  knowledge\  ...   (the Alfred app)
rem ======================================================================
setlocal EnableExtensions DisableDelayedExpansion
title Alfred

rem --- Work from this file's own folder (any drive letter, spaces, brackets) ---
pushd "%~dp0" || goto :nodata
echo.
echo  Could not find or prepare the data file (data\alfred.duckdb).
echo  Download Alfred again and extract the whole zip before starting.
echo.
pause
popd
exit /b 1

:nofolder

rem --- Plain-text UTF-8 console so names and symbols print correctly ---
chcp 65001 >nul 2>&1

rem --- Keep Python self-contained: no user site, no .pyc writes to the stick ---
set "PYTHONDONTWRITEBYTECODE=1"
set "PYTHONNOUSERSITE=1"
set "PYTHONUTF8=1"
set "PYTHONHOME="
set "PYTHONPATH="

rem --- Corporate proxy (only if IT gives you one; remove "rem" to use) ---
rem  Python normally picks up the Windows proxy setting by itself. If Alfred
rem  says it cannot reach the API, ask IT for the proxy address and use:
rem set "HTTPS_PROXY=http://proxy.example.com:8080"
rem set "HTTP_PROXY=http://proxy.example.com:8080"
set "NO_PROXY=127.0.0.1,localhost"
rem  If IT gives you a company certificate file (.pem) for HTTPS inspection:
rem set "SSL_CERT_FILE=%~dp0company-root-ca.pem"

if not exist "python\python.exe" goto :nopython
if not exist "app\__main__.py" goto :noapp

rem --- First start from the GitHub download: rebuild the database from its 2 parts ---
if not exist "data\alfred.duckdb" if exist "data\alfred.duckdb.part1" (
  echo  First start: preparing the data, one moment...
  copy /b "data\alfred.duckdb.part1"+"data\alfred.duckdb.part2" "data\alfred.duckdb" >nul || goto :nodata
)
if not exist "data\alfred.duckdb" goto :nodata

echo.
echo  Starting Alfred... your browser will open in a moment.
echo  Ask anything about the Africa network. Synthetic data, read-only.
echo  Keep this window open while you use Alfred. Close it to stop.
echo.

rem  -X utf8 / -B / -s repeat the settings above as command-line switches,
rem  because a portable (isolated) Python may ignore PYTHON* variables.
"python\python.exe" -X utf8 -B -s -m app %*
set "RC=%ERRORLEVEL%"

if "%RC%"=="0" goto :stopped
echo.
echo  ------------------------------------------------------------------
echo   Alfred stopped with an error (code %RC%). Nothing was changed on
echo   this laptop. The message above says what went wrong.
echo.
echo   Common causes:
echo    - "blocked by group policy" or "Access is denied": the company
echo      blocks programs on USB drives. Ask IT to allow it.
echo    - "Windows protected your PC": click "More info" then "Run anyway",
echo      only if you trust where this stick came from.
echo    - "cannot reach" / "connection" errors: see the proxy lines at the
echo      top of this file (right-click, Edit) or ask IT for the proxy.
echo  ------------------------------------------------------------------
echo.
pause
popd
exit /b %RC%

:stopped
echo.
echo  Alfred has stopped.
pause
popd
exit /b 0

:nopython
echo.
echo  Could not find the portable Python at:
echo     "%CD%\python\python.exe"
echo  Copy the "python" folder next to this file, then try again.
echo.
pause
popd
exit /b 1

:noapp
echo.
echo  Could not find the Alfred app (app\__main__.py) in:
echo     "%CD%"
echo  Put this file in the Alfred folder (next to "app" and "engine").
echo.
pause
popd
exit /b 1

:nodata
echo.
echo  Could not find or prepare the data file (data\alfred.duckdb).
echo  Download Alfred again and extract the whole zip before starting.
echo.
pause
popd
exit /b 1

:nofolder
echo.
echo  Could not open the folder this file is in. Copy the Alfred folder
echo  to a normal drive letter (for example E:\Alfred) and try again.
echo.
pause
exit /b 1
