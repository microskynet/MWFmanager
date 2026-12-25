@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist icon.ico python make_icon.py
pyinstaller --noconfirm --onefile --windowed --icon icon.ico --name MWFmanager main.py
if errorlevel 1 (
    echo.
    echo Build failed.
    pause
    exit /b 1
)
echo.
echo Build complete: %~dp0dist\MWFmanager.exe
pause
