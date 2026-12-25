@echo off
setlocal EnableExtensions
title KaBee Windows EXE Builder
chcp 65001 >nul
pushd "%~dp0"
if errorlevel 1 goto NO_FOLDER

echo ========================================
echo       KaBee Windows EXE Builder
echo ========================================
echo.

echo [1/5] Checking required project files...
if not exist "desktop_pet.py" goto MISSING_FILES
if not exist "KaBeeDesktopPet.spec" goto MISSING_FILES
if not exist "requirements.txt" goto MISSING_FILES
if not exist "requirements-build.txt" goto MISSING_FILES
if not exist "pet_walk.gif" goto MISSING_FILES
if not exist "pet_eat_cookie.gif" goto MISSING_FILES
if not exist "pet_drink_milk.gif" goto MISSING_FILES
if not exist "pet_eat_strawberry.gif" goto MISSING_FILES
if not exist "KaBee.ico" goto MISSING_FILES

echo [2/5] Checking Python...
where python >nul 2>&1
if errorlevel 1 goto NO_PYTHON
python -c "import sys,struct; print('Detected Python '+sys.version.split()[0]+' ('+str(struct.calcsize('P')*8)+'-bit)'); raise SystemExit(0 if sys.version_info >= (3,10) and struct.calcsize('P')*8 == 64 else 1)"
if errorlevel 1 goto BAD_PYTHON

echo.
echo [3/5] Preparing an isolated build environment...
if not exist ".venv\Scripts\python.exe" (
  python -m venv ".venv"
  if errorlevel 1 goto VENV_FAILED
)
set "VENV_PY=%CD%\.venv\Scripts\python.exe"
if not exist "%VENV_PY%" goto VENV_FAILED
echo.
echo [4/5] Installing dependencies...
"%VENV_PY%" -m pip install -r requirements-build.txt
if errorlevel 1 goto INSTALL_FAILED

echo.
echo [5/5] Building KaBeeDesktopPet.exe...
"%VENV_PY%" -m PyInstaller --noconfirm --clean KaBeeDesktopPet.spec
if errorlevel 1 goto BUILD_FAILED
if not exist "dist\KaBeeDesktopPet.exe" goto EXE_MISSING
if exist "KaBee.ico" copy /Y "KaBee.ico" "dist\KaBee.ico" >nul

echo.
echo ========================================
echo BUILD SUCCESSFUL
echo EXE: %CD%\dist\KaBeeDesktopPet.exe
echo ========================================
echo The dist folder will now open.
start "" explorer "%CD%\dist"
echo.
echo Press any key to close this window.
pause >nul
popd
exit /b 0

:NO_FOLDER
echo ERROR: Cannot open the project folder.
goto FAILED
:NO_PYTHON
echo ERROR: The command "python" was not found.
echo Install Python 3.10+ 64-bit and enable Add Python to PATH.
goto FAILED
:BAD_PYTHON
echo ERROR: Python 3.10 or newer, 64-bit, is required.
goto FAILED
:MISSING_FILES
echo ERROR: One or more required project files are missing.
echo Re-extract the complete KaBee build package, then run this file again.
goto FAILED
:VENV_FAILED
echo ERROR: Could not create the local .venv environment.
goto FAILED
:INSTALL_FAILED
echo ERROR: Dependency installation failed. Check internet access and the messages above.
goto FAILED
:BUILD_FAILED
echo ERROR: PyInstaller failed. Review the messages above.
goto FAILED
:EXE_MISSING
echo ERROR: Build ended but dist\KaBeeDesktopPet.exe was not created.
goto FAILED
:FAILED
echo.
echo BUILD FAILED. Copy this window's error text and send it to ChatGPT.
echo.
pause
popd
exit /b 1
