@echo off
REM ============================================================
REM Tally to Odoo Migration Tool - Windows Setup Script
REM ============================================================
REM This script will:
REM   1. Check if Python is installed
REM   2. Download and install Python if not found
REM   3. Create a virtual environment
REM   4. Install all required packages
REM ============================================================

setlocal EnableDelayedExpansion

echo.
echo ============================================================
echo    TALLY TO ODOO MIGRATION TOOL - SETUP
echo ============================================================
echo.

REM Set Python version to install
set PYTHON_VERSION=3.11.8
set PYTHON_INSTALLER=python-%PYTHON_VERSION%-amd64.exe
set PYTHON_URL=https://www.python.org/ftp/python/%PYTHON_VERSION%/%PYTHON_INSTALLER%

REM Get the directory where this script is located
set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

echo [1/5] Checking for Python installation...
echo.

REM Check if Python is available
python --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    for /f "tokens=2" %%i in ('python --version 2^>^&1') do set PYTHON_VER=%%i
    echo       Python !PYTHON_VER! found.
    set PYTHON_CMD=python
    goto :check_pip
)

REM Check with python3 command
python3 --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    for /f "tokens=2" %%i in ('python3 --version 2^>^&1') do set PYTHON_VER=%%i
    echo       Python !PYTHON_VER! found.
    set PYTHON_CMD=python3
    goto :check_pip
)

REM Check in common installation paths
set PYTHON_PATHS=C:\Python311\python.exe;C:\Python310\python.exe;C:\Python39\python.exe
set PYTHON_PATHS=%PYTHON_PATHS%;%LOCALAPPDATA%\Programs\Python\Python311\python.exe
set PYTHON_PATHS=%PYTHON_PATHS%;%LOCALAPPDATA%\Programs\Python\Python310\python.exe

for %%p in (%PYTHON_PATHS%) do (
    if exist "%%p" (
        for /f "tokens=2" %%i in ('"%%p" --version 2^>^&1') do set PYTHON_VER=%%i
        echo       Python !PYTHON_VER! found at %%p
        set PYTHON_CMD=%%p
        goto :check_pip
    )
)

REM Python not found - need to install
echo       Python not found. Will download and install...
echo.
goto :install_python

:install_python
echo [2/5] Downloading Python %PYTHON_VERSION%...
echo.

REM Check if installer already exists
if exist "%TEMP%\%PYTHON_INSTALLER%" (
    echo       Installer already downloaded.
) else (
    REM Try to download using PowerShell
    echo       Downloading from %PYTHON_URL%
    echo       Please wait...
    powershell -Command "& {[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%PYTHON_URL%' -OutFile '%TEMP%\%PYTHON_INSTALLER%'}" 2>nul

    if not exist "%TEMP%\%PYTHON_INSTALLER%" (
        echo.
        echo ERROR: Failed to download Python installer.
        echo.
        echo Please download Python manually from:
        echo    https://www.python.org/downloads/
        echo.
        echo Make sure to check "Add Python to PATH" during installation.
        echo Then run this script again.
        echo.
        pause
        exit /b 1
    )
    echo       Download complete.
)

echo.
echo [3/5] Installing Python %PYTHON_VERSION%...
echo.
echo       This will install Python with the following options:
echo       - Add Python to PATH
echo       - Install pip
echo       - Install for all users (requires admin)
echo.
echo       If UAC prompt appears, please click "Yes"
echo.

REM Install Python silently with PATH option
"%TEMP%\%PYTHON_INSTALLER%" /passive InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=1

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ERROR: Python installation failed.
    echo Please install Python manually from https://www.python.org/downloads/
    echo Make sure to check "Add Python to PATH" during installation.
    pause
    exit /b 1
)

echo       Python installed successfully.
echo.
echo       NOTE: You may need to restart this script for PATH changes to take effect.
echo.

REM Refresh PATH
set "PATH=%LOCALAPPDATA%\Programs\Python\Python311\;%LOCALAPPDATA%\Programs\Python\Python311\Scripts\;%PATH%"

REM Verify installation
python --version >nul 2>&1
if %ERRORLEVEL% EQU 0 (
    set PYTHON_CMD=python
) else (
    set PYTHON_CMD=%LOCALAPPDATA%\Programs\Python\Python311\python.exe
)

:check_pip
echo.
echo [2/5] Checking pip installation...
%PYTHON_CMD% -m pip --version >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo       Installing pip...
    %PYTHON_CMD% -m ensurepip --upgrade
)
echo       pip is available.

:create_venv
echo.
echo [3/5] Creating virtual environment...
echo.

REM Remove old venv if exists
if exist "venv" (
    echo       Removing existing virtual environment...
    rmdir /s /q venv 2>nul
)

%PYTHON_CMD% -m venv venv
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to create virtual environment.
    pause
    exit /b 1
)
echo       Virtual environment created.

:activate_venv
echo.
echo [4/5] Activating virtual environment and installing packages...
echo.

REM Activate virtual environment
call venv\Scripts\activate.bat

REM Upgrade pip in venv
python -m pip install --upgrade pip --quiet

REM Install required packages
echo       Installing requests...
pip install requests --quiet
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to install requests
    goto :install_error
)

echo       Installing xmltodict...
pip install xmltodict --quiet
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to install xmltodict
    goto :install_error
)

echo       Installing pandas...
pip install pandas --quiet
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to install pandas
    goto :install_error
)

echo       Installing openpyxl...
pip install openpyxl --quiet
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Failed to install openpyxl
    goto :install_error
)

echo       Installing lxml...
pip install lxml --quiet
if %ERRORLEVEL% NEQ 0 (
    echo WARNING: Failed to install lxml (optional)
)

echo.
echo       All packages installed successfully.

:verify_installation
echo.
echo [5/5] Verifying installation...
echo.

python -c "import requests; import xmltodict; import pandas; import openpyxl; print('All modules imported successfully!')"
if %ERRORLEVEL% NEQ 0 (
    echo ERROR: Module verification failed.
    goto :install_error
)

:success
echo.
echo ============================================================
echo    SETUP COMPLETE!
echo ============================================================
echo.
echo    To run the migration tool:
echo.
echo    1. Open Command Prompt in this folder
echo.
echo    2. Activate the virtual environment:
echo       venv\Scripts\activate
echo.
echo    3. Run with demo data (test):
echo       python run.py --demo
echo.
echo    4. Run full migration (Tally must be running):
echo       python run.py --from-date 01-04-2024 --to-date 31-03-2025
echo.
echo    Output files will be created in the 'output' folder.
echo.
echo ============================================================
echo.

REM Create a convenience run script
echo @echo off > run_migration.bat
echo call venv\Scripts\activate >> run_migration.bat
echo python run.py %%* >> run_migration.bat
echo pause >> run_migration.bat

echo Created 'run_migration.bat' for easy execution.
echo.

pause
exit /b 0

:install_error
echo.
echo ============================================================
echo    SETUP FAILED
echo ============================================================
echo.
echo    Please try the following:
echo    1. Run this script as Administrator
echo    2. Check your internet connection
echo    3. Manually install packages:
echo       pip install requests xmltodict pandas openpyxl
echo.
pause
exit /b 1
