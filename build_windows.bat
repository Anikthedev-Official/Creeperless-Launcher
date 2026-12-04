@echo off
setlocal

where pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo PyInstaller not found. Installing...
    pip install pyinstaller
)

pyinstaller --noconfirm --onefile --windowed ^
    --paths "helpers" ^
    --paths "utils" ^
    --collect-all customtkinter ^
    --collect-all helpers ^
    --collect-all utils ^
    --add-data "helpers;helpers" ^
    --add-data "utils;utils" ^
    --name "CreeperLessLauncher" ^
    --icon "icon.ico" ^
    --add-data "background.png;." ^
    --add-data "banner.png;." ^
    --add-data "icon.png;." ^
    --add-data "images;images" ^
    mc_gui.py

echo.
echo Build complete! Portable EXE is at: dist\CreeperLessLauncher.exe
endlocal
