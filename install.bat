@echo off
:: install.bat — Windows нэг командаар суулгах
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo ╔══════════════════════════════════════════════════╗
echo ║     MongoDB Backup Manager — Install             ║
echo ╚══════════════════════════════════════════════════╝
echo.

:: Python шалгах
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo   [ERROR] Python олдсонгүй
    echo   Татаж авах: https://www.python.org/downloads/
    echo   PATH-д нэмэхээ мартуузай
    pause
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo   [OK] Python %PYVER% олдлоо

:: Setup ажиллуулах
echo.
echo   Setup ажиллуулж байна...
python setup.py
if %errorlevel% neq 0 (
    echo.
    echo   [ERROR] Setup амжилтгүй боллоо
    pause
    exit /b 1
)

echo.
echo   Суулгалт дууслаа!
echo.
echo   Ажиллуулах:
echo     start-ui.bat    -- Web UI нээх
echo     start.bat list  -- Project жагсаалт
echo.
pause
