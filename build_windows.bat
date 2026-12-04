@echo off
setlocal

where pyinstaller >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo PyInstaller not found. Installing...
    pip install pyinstaller
)

pyinstaller --noconfirm --onefile --windowed ^
    --name "MCLauncher" ^
    --add-data "background.png;." ^
    --add-data "banner.png;." ^
    --add-data "images;images" ^
    --add-data "utils\configutils\launcher_config.json;utils\configutils" ^
    mc_gui.py

echo.
echo Build complete! Portable EXE is at: dist\MCLauncher.exe
endlocal
