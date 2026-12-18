@echo off
rem ============================================================================
rem  Builds "1572 The Lost Expedition" as a stand-alone Windows program and zips it.
rem
rem    build_exe.bat                  tests, build, self-test, zip
rem    build_exe.bat --skip-tests     skip the pytest run (faster)
rem    build_exe.bat --out D:\builds  build somewhere else (default: %USERPROFILE%\1572-build)
rem
rem  Result:  OUT\1572-TheLostExpedition-windows.zip   (copy this to the other PC, unzip, double-click the .exe)
rem  Python is found in this order: %PYTHON% if set, %USERPROFILE%\venvs\1572, .venv in this folder, "py -3.12", "python".
rem  To use a specific interpreter:  set PYTHON=C:\path\to\python.exe   and then run this file.
rem  Build outside OneDrive (the default is fine): the build is thousands of small files.
rem ============================================================================
setlocal EnableExtensions
cd /d "%~dp0"

set "RUN_TESTS=1"
set "OUT=%USERPROFILE%\1572-build"

:parse
if "%~1"=="" goto parsed
if /i "%~1"=="--skip-tests" set "RUN_TESTS=0" & shift & goto parse
if /i "%~1"=="--out" set "OUT=%~2" & shift & shift & goto parse
echo Unknown option: %~1
echo Usage: build_exe.bat [--skip-tests] [--out FOLDER]
goto fail
:parsed

rem ---- find Python -----------------------------------------------------------
set PY=
if defined PYTHON set PY="%PYTHON%"
if not defined PY if exist "%USERPROFILE%\venvs\1572\Scripts\python.exe" set PY="%USERPROFILE%\venvs\1572\Scripts\python.exe"
if not defined PY if exist ".venv\Scripts\python.exe" set PY="%CD%\.venv\Scripts\python.exe"
if not defined PY py -3.12 --version >nul 2>&1 && set PY=py -3.12
if not defined PY where python >nul 2>&1 && set PY=python
if not defined PY goto nopython

echo.
echo === Using Python:
%PY% --version
if errorlevel 1 goto nopython
%PY% -c "import sys; print(sys.executable)"
if not exist "%OUT%\logs" mkdir "%OUT%\logs"

rem ---- packages --------------------------------------------------------------
echo.
echo === Installing / checking packages (PySide6, PyInstaller) ...
%PY% -m pip install --disable-pip-version-check -r requirements.txt "pyinstaller>=6" pytest > "%OUT%\logs\pip.log" 2>&1
if errorlevel 1 goto pipfail
echo Packages OK.

rem ---- tests -----------------------------------------------------------------
if "%RUN_TESTS%"=="0" goto build
echo.
echo === Running the automated tests ^(about a minute^) ...
set "QT_QPA_PLATFORM=offscreen"
%PY% -m pytest -q --tb=short -rf -p no:cacheprovider > "%OUT%\logs\tests.log" 2>&1
set "TESTS_RC=%ERRORLEVEL%"
set "QT_QPA_PLATFORM="
if not "%TESTS_RC%"=="0" goto testfail
powershell -NoProfile -Command "Get-Content -Tail 3 -LiteralPath '%OUT%\logs\tests.log'"

:build
echo.
echo === Building ^(a few minutes^) ...
%PY% tools\build_exe.py --out "%OUT%"
if errorlevel 1 goto buildfail

echo.
echo ============================================================================
echo  DONE.  Copy this file to the other PC, unzip it anywhere, and run
echo  "1572 The Lost Expedition.exe":
echo.
echo    %OUT%\1572-TheLostExpedition-windows.zip
echo ============================================================================
if exist "%OUT%\1572-TheLostExpedition-windows.zip" explorer /select,"%OUT%\1572-TheLostExpedition-windows.zip"
set "RC=0"
goto end

:pipfail
echo.
echo *** Package install failed.  Last lines of the log:
powershell -NoProfile -Command "Get-Content -Tail 25 -LiteralPath '%OUT%\logs\pip.log'"
echo.
echo Full log: %OUT%\logs\pip.log
goto fail

:testfail
echo.
echo *** Tests failed ^(this is the test run, not the packaging^).  Last lines of the log:
powershell -NoProfile -Command "Get-Content -Tail 40 -LiteralPath '%OUT%\logs\tests.log'"
echo.
echo Full log: %OUT%\logs\tests.log
echo To build anyway, run:  build_exe.bat --skip-tests
goto fail

:buildfail
echo.
echo *** Packaging failed.  Full build log: %OUT%\logs\build.log
goto fail

:nopython
echo.
echo Could not find Python 3.12.  Install it from python.org, or set PYTHON to your python.exe, for example:
echo    set PYTHON=C:\Users\%USERNAME%\venvs\1572\Scripts\python.exe
goto fail

:fail
echo.
echo *** BUILD FAILED ***
set "RC=1"

:end
echo.
if not defined NOPAUSE pause
exit /b %RC%
