@echo off
REM ============================================================
REM Tally to Odoo Migration - Setup and Run
REM ============================================================
REM Supports multiple companies in Tally Prime Silver
REM ============================================================

echo.
echo ============================================================
echo    TALLY TO ODOO MIGRATION TOOL
echo    (Supports Multiple Companies)
echo ============================================================
echo.

REM ============================================================
REM CONFIGURATION - EDIT THESE VALUES
REM ============================================================
set TALLY_HOST=localhost
set TALLY_PORT=9000
set TALLY_USER=a
set TALLY_PASSWORD=a

REM Leave COMPANY_NAME empty to use active company, or set specific name
REM Example: set COMPANY_NAME=ABC Pvt Ltd
set COMPANY_NAME=

set FROM_DATE=01-04-2025
set TO_DATE=05-02-2026
set COMPANY_STATE_CODE=33
set OUTPUT_DIR=output
REM ============================================================

set SCRIPT_DIR=%~dp0
cd /d "%SCRIPT_DIR%"

echo Configuration:
echo   Tally: %TALLY_HOST%:%TALLY_PORT%
echo   Company: %COMPANY_NAME% (empty = active company)
echo   Date Range: %FROM_DATE% to %TO_DATE%
echo   State Code: %COMPANY_STATE_CODE%
echo.

REM ============================================================
REM Check if user wants to list companies first
REM ============================================================
if "%1"=="--list" goto :LIST_COMPANIES
if "%1"=="-l" goto :LIST_COMPANIES

REM ============================================================
REM Delete old venv if corrupted
REM ============================================================
if exist "venv" (
    if not exist "venv\Scripts\python.exe" (
        echo Removing corrupted venv...
        rmdir /s /q venv 2>nul
        timeout /t 2 /nobreak >nul
    )
)

REM ============================================================
REM FIND PYTHON
REM ============================================================
echo [Step 1] Looking for Python...

set PY=

REM Check user-installed Python
for %%V in (313 312 311 310 39) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
        set "PY=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
        goto :GOT_PYTHON
    )
)

REM Check system Python
for %%V in (313 312 311 310 39) do (
    if exist "C:\Python%%V\python.exe" (
        set "PY=C:\Python%%V\python.exe"
        goto :GOT_PYTHON
    )
)

for %%V in (313 312 311 310 39) do (
    if exist "%ProgramFiles%\Python%%V\python.exe" (
        set "PY=%ProgramFiles%\Python%%V\python.exe"
        goto :GOT_PYTHON
    )
)

echo    Python not found. Installing...
goto :INSTALL_PYTHON

:INSTALL_PYTHON
echo.
echo [Step 2] Installing Python 3.11...

set PYURL=https://www.python.org/ftp/python/3.11.8/python-3.11.8-amd64.exe
set PYINST=%TEMP%\python-3.11.8-amd64.exe

if not exist "%PYINST%" (
    echo    Downloading Python...
    powershell -Command "[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%PYURL%' -OutFile '%PYINST%'" 2>nul
)

if not exist "%PYINST%" (
    echo    ERROR: Download failed!
    echo    Please install Python manually from https://www.python.org/downloads/
    echo    Check "Add Python to PATH" during install!
    pause
    exit /b 1
)

echo    Installing (please wait)...
"%PYINST%" /passive InstallAllUsers=0 PrependPath=1 Include_test=0
timeout /t 15 /nobreak >nul

set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"

if not exist "%PY%" (
    echo    ERROR: Install failed. Please install Python manually.
    pause
    exit /b 1
)

:GOT_PYTHON
echo    Found Python: %PY%

REM ============================================================
REM CREATE VENV
REM ============================================================
echo.
echo [Step 3] Setting up environment...

if not exist "venv\Scripts\python.exe" (
    "%PY%" -m venv venv
)

if not exist "venv\Scripts\python.exe" (
    echo    ERROR: Could not create virtual environment!
    pause
    exit /b 1
)

REM ============================================================
REM INSTALL PACKAGES
REM ============================================================
echo.
echo [Step 4] Installing packages...

venv\Scripts\python.exe -m pip install --upgrade pip --quiet 2>nul
venv\Scripts\python.exe -m pip install requests xmltodict pandas openpyxl lxml --quiet 2>nul

REM ============================================================
REM VERIFY
REM ============================================================
echo.
echo [Step 5] Verifying...

venv\Scripts\python.exe -c "import requests, xmltodict, pandas, openpyxl; print('    All modules OK')" 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo    Installing packages again...
    venv\Scripts\python.exe -m pip install requests xmltodict pandas openpyxl --force-reinstall --quiet
)

REM ============================================================
REM RUN MIGRATION DIRECTLY
REM ============================================================
echo.
echo [Step 6] Starting migration...

REM ============================================================
REM RUN MIGRATION
REM ============================================================
:RUN_MIGRATION
echo.
echo ============================================================
echo    RUNNING MIGRATION
echo ============================================================
echo.

if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

REM Build command with or without company name
if "%COMPANY_NAME%"=="" (
    echo    Using active company in Tally...
    venv\Scripts\python.exe run.py --from-date %FROM_DATE% --to-date %TO_DATE% --company-state %COMPANY_STATE_CODE% --output-dir %OUTPUT_DIR%
) else (
    echo    Using company: %COMPANY_NAME%
    venv\Scripts\python.exe run.py --from-date %FROM_DATE% --to-date %TO_DATE% --company-state %COMPANY_STATE_CODE% --output-dir %OUTPUT_DIR% --company "%COMPANY_NAME%"
)

echo.
echo ============================================================
if %ERRORLEVEL% EQU 0 (
    echo    SUCCESS!
) else (
    echo    COMPLETED - Check error_log.xlsx for any issues
)
echo ============================================================
echo.
echo    Files in: %SCRIPT_DIR%%OUTPUT_DIR%\
echo.
echo    Import into Odoo in this order:
echo      1. customers.xlsx
echo      2. products.xlsx
echo      3. invoices.xlsx
echo.

start "" "%SCRIPT_DIR%%OUTPUT_DIR%" 2>nul
pause
exit /b 0

REM ============================================================
REM LIST COMPANIES ONLY
REM ============================================================
:LIST_COMPANIES
echo.
echo Listing companies in Tally...
echo.

if not exist "venv\Scripts\python.exe" (
    echo ERROR: Please run the script without --list first to setup Python.
    pause
    exit /b 1
)

venv\Scripts\python.exe run.py --list-companies
pause
exit /b 0
