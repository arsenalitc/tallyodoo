@echo off
REM ============================================================
REM Tally to Odoo Migration Tool - Setup and Run Script
REM ============================================================
setlocal EnableDelayedExpansion

echo.
echo ============================================================
echo    TALLY TO ODOO MIGRATION TOOL
echo ============================================================
echo.

REM ============================================================
REM CONFIGURATION - EDIT THESE VALUES AS NEEDED
REM ============================================================
set TALLY_HOST=localhost
set TALLY_PORT=9000
set TALLY_USER=a
set TALLY_PASSWORD=a
set FROM_DATE=01-04-2024
set TO_DATE=31-03-2025
set COMPANY_STATE_CODE=27
set OUTPUT_DIR=output
REM ============================================================

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

echo Configuration:
echo   Tally Host: %TALLY_HOST%:%TALLY_PORT%
echo   Tally User: %TALLY_USER%
echo   Date Range: %FROM_DATE% to %TO_DATE%
echo   Company State: %COMPANY_STATE_CODE%
echo   Output Dir: %OUTPUT_DIR%
echo.

REM ============================================================
REM STEP 1: Find or Install Python
REM ============================================================
echo [Step 1/6] Checking for Python...

set PYTHON_EXE=

REM Check common installation paths first (skip Windows Store alias)
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" (
    set PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe
    goto :found_python
)
if exist "%LOCALAPPDATA%\Programs\Python\Python311\python.exe" (
    set PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe
    goto :found_python
)
if exist "%LOCALAPPDATA%\Programs\Python\Python310\python.exe" (
    set PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python310\python.exe
    goto :found_python
)
if exist "C:\Python312\python.exe" (
    set PYTHON_EXE=C:\Python312\python.exe
    goto :found_python
)
if exist "C:\Python311\python.exe" (
    set PYTHON_EXE=C:\Python311\python.exe
    goto :found_python
)
if exist "C:\Python310\python.exe" (
    set PYTHON_EXE=C:\Python310\python.exe
    goto :found_python
)
if exist "%ProgramFiles%\Python312\python.exe" (
    set PYTHON_EXE=%ProgramFiles%\Python312\python.exe
    goto :found_python
)
if exist "%ProgramFiles%\Python311\python.exe" (
    set PYTHON_EXE=%ProgramFiles%\Python311\python.exe
    goto :found_python
)

REM Python not found - need to install
echo    Python not found. Will download and install...
goto :install_python

:found_python
echo    Found Python at: %PYTHON_EXE%
goto :create_venv

:install_python
echo.
echo [Step 2/6] Downloading and Installing Python...
echo.

set PYTHON_VERSION=3.11.8
set PYTHON_INSTALLER=python-%PYTHON_VERSION%-amd64.exe
set PYTHON_URL=https://www.python.org/ftp/python/%PYTHON_VERSION%/%PYTHON_INSTALLER%
set INSTALLER_PATH=%TEMP%\%PYTHON_INSTALLER%

REM Download Python installer
if not exist "%INSTALLER_PATH%" (
    echo    Downloading Python %PYTHON_VERSION%...
    echo    URL: %PYTHON_URL%
    echo    Please wait, this may take a few minutes...
    echo.

    powershell -Command "& {[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest -Uri '%PYTHON_URL%' -OutFile '%INSTALLER_PATH%'}"

    if not exist "%INSTALLER_PATH%" (
        echo.
        echo    ERROR: Download failed!
        echo.
        echo    Please download Python manually:
        echo    1. Go to https://www.python.org/downloads/
        echo    2. Download Python 3.11 or 3.12
        echo    3. Run installer and CHECK "Add Python to PATH"
        echo    4. Run this script again
        echo.
        pause
        exit /b 1
    )
    echo    Download complete.
) else (
    echo    Using cached installer.
)

echo.
echo    Installing Python %PYTHON_VERSION%...
echo    (A UAC prompt may appear - click Yes)
echo.

REM Install Python - InstallAllUsers=0 installs for current user only (no admin needed)
"%INSTALLER_PATH%" /passive InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=1

REM Wait for installation to complete
echo    Waiting for installation to complete...
timeout /t 10 /nobreak >nul

REM Set Python path after installation
set PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python311\python.exe

if not exist "%PYTHON_EXE%" (
    echo.
    echo    ERROR: Python installation may have failed.
    echo    Please install Python manually from https://www.python.org/downloads/
    echo    Make sure to check "Add Python to PATH"
    echo.
    pause
    exit /b 1
)

echo    Python installed successfully!

:create_venv
echo.
echo [Step 3/6] Creating virtual environment...

REM Remove old venv if corrupted
if exist "venv" (
    if not exist "venv\Scripts\python.exe" (
        echo    Removing corrupted virtual environment...
        rmdir /s /q venv 2>nul
    )
)

REM Create new venv if needed
if not exist "venv\Scripts\python.exe" (
    echo    Creating new virtual environment...
    "%PYTHON_EXE%" -m venv venv

    if not exist "venv\Scripts\python.exe" (
        echo    ERROR: Failed to create virtual environment!
        echo    Try running as Administrator or check disk space.
        pause
        exit /b 1
    )
)

echo    Virtual environment ready.

:install_packages
echo.
echo [Step 4/6] Installing required packages...

REM Use the venv python directly (not activate)
set VENV_PYTHON=%SCRIPT_DIR%venv\Scripts\python.exe
set VENV_PIP=%SCRIPT_DIR%venv\Scripts\pip.exe

REM Upgrade pip first
echo    Upgrading pip...
"%VENV_PYTHON%" -m pip install --upgrade pip --quiet 2>nul

echo    Installing requests...
"%VENV_PIP%" install requests --quiet 2>nul
if %ERRORLEVEL% NEQ 0 (
    "%VENV_PYTHON%" -m pip install requests --quiet
)

echo    Installing xmltodict...
"%VENV_PIP%" install xmltodict --quiet 2>nul
if %ERRORLEVEL% NEQ 0 (
    "%VENV_PYTHON%" -m pip install xmltodict --quiet
)

echo    Installing pandas...
"%VENV_PIP%" install pandas --quiet 2>nul
if %ERRORLEVEL% NEQ 0 (
    "%VENV_PYTHON%" -m pip install pandas --quiet
)

echo    Installing openpyxl...
"%VENV_PIP%" install openpyxl --quiet 2>nul
if %ERRORLEVEL% NEQ 0 (
    "%VENV_PYTHON%" -m pip install openpyxl --quiet
)

echo    Installing lxml...
"%VENV_PIP%" install lxml --quiet 2>nul

echo    Packages installed.

:verify_packages
echo.
echo [Step 5/6] Verifying installation...

"%VENV_PYTHON%" -c "import requests; import xmltodict; import pandas; import openpyxl; print('    All modules verified OK')"
if %ERRORLEVEL% NEQ 0 (
    echo    WARNING: Some modules may not be installed correctly.
    echo    Attempting to reinstall...
    "%VENV_PYTHON%" -m pip install requests xmltodict pandas openpyxl --force-reinstall
)

:run_migration
echo.
echo [Step 6/6] Running Tally to Odoo Migration...
echo.
echo ============================================================
echo    STARTING MIGRATION
echo ============================================================
echo.
echo    Make sure Tally is running with a company loaded!
echo    Connecting to %TALLY_HOST%:%TALLY_PORT%
echo.

REM Create output directory
if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

REM Set environment variables for Python script
set TALLY_HOST=%TALLY_HOST%
set TALLY_PORT=%TALLY_PORT%
set TALLY_USER=%TALLY_USER%
set TALLY_PASSWORD=%TALLY_PASSWORD%

REM Run the migration using venv python
"%VENV_PYTHON%" run.py --from-date %FROM_DATE% --to-date %TO_DATE% --company-state %COMPANY_STATE_CODE% --output-dir %OUTPUT_DIR%

if %ERRORLEVEL% NEQ 0 (
    echo.
    echo ============================================================
    echo    MIGRATION COMPLETED WITH WARNINGS/ERRORS
    echo ============================================================
) else (
    echo.
    echo ============================================================
    echo    MIGRATION COMPLETED SUCCESSFULLY
    echo ============================================================
)

echo.
echo    Output files location: %SCRIPT_DIR%%OUTPUT_DIR%\
echo.
echo    Files generated:
echo      - customers.xlsx    (Import 1st into Odoo)
echo      - products.xlsx     (Import 2nd into Odoo)
echo      - invoices.xlsx     (Import 3rd into Odoo)
echo      - error_log.xlsx    (Check for issues)
echo.

REM Open output folder
if exist "%OUTPUT_DIR%" (
    echo    Opening output folder...
    start "" "%SCRIPT_DIR%%OUTPUT_DIR%"
)

echo.
pause
exit /b 0
