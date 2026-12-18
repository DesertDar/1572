@echo off
rem ============================================================================
rem  Launches "1572: The Lost Expedition" straight from the source code in this folder,
rem  so it always runs the most current code (no build step, no .exe needed).
rem
rem    play_1572.bat                    resume where you left off (autosave) / normal start
rem    play_1572.bat --new              start a new game
rem    play_1572.bat --new --seed 1     new game with fixed dice (repeatable)
rem    play_1572.bat --load file.json   open a save file
rem    play_1572.bat --board Board.jpg  show the full printed board instead of the map-only view
rem
rem  Python is found in this order: %PYTHON% if set, %USERPROFILE%\venvs\1572, .venv in this folder,
rem  "py -3.12", "python".  If PySide6 is missing it is installed automatically (one time).
rem  Double-click it, or put a shortcut to it on your desktop.
rem ============================================================================
setlocal EnableExtensions
cd /d "%~dp0"

rem ---- find Python -----------------------------------------------------------
set PY=
if defined PYTHON set PY="%PYTHON%"
if not defined PY if exist "%USERPROFILE%\venvs\1572\Scripts\python.exe" set PY="%USERPROFILE%\venvs\1572\Scripts\python.exe"
if not defined PY if exist ".venv\Scripts\python.exe" set PY="%CD%\.venv\Scripts\python.exe"
if not defined PY py -3.12 --version >nul 2>&1 && set PY=py -3.12
if not defined PY where python >nul 2>&1 && set PY=python
if not defined PY goto nopython

%PY% --version >nul 2>&1
if errorlevel 1 goto nopython

rem ---- make sure the GUI library is installed --------------------------------
%PY% -c "import PySide6" >nul 2>&1
if errorlevel 1 (
    echo PySide6 is not installed for this Python - installing it now ^(one time^) ...
    %PY% -m pip install --quiet --disable-pip-version-check -r requirements.txt
    if errorlevel 1 goto fail
)

rem ---- play ------------------------------------------------------------------
%PY% -m lost_expedition.gui %*
if errorlevel 1 goto fail
exit /b 0

:nopython
echo.
echo Could not find Python 3.12.  Install it from https://www.python.org/downloads/
echo or set the PYTHON variable first, e.g.:   set PYTHON=C:\path\to\python.exe
goto fail

:fail
echo.
echo The game did not start or closed with an error ^(see above^).
pause
exit /b 1
