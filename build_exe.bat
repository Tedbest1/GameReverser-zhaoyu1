@echo off
echo ========================================
echo  Building GameReverser@zhaoyu18.exe
echo ========================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found! Please install Python 3.9+
    pause
    exit /b 1
)

:: Install dependencies
echo [1/3] Installing dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies
    pause
    exit /b 1
)

:: Build exe
echo [2/3] Building executable...
pyinstaller --name "GameReverser@zhaoyu18" ^
    --onefile ^
    --noconsole ^
    --add-data "src;src" ^
    --hidden-import PyQt5 ^
    --hidden-import PyQt5.QtWidgets ^
    --hidden-import PyQt5.QtCore ^
    --hidden-import PyQt5.QtGui ^
    --hidden-import websockets ^
    --hidden-import PIL ^
    --clean ^
    main.py

if errorlevel 1 (
    echo [ERROR] Build failed
    pause
    exit /b 1
)

echo.
echo [3/3] Build complete!
echo.
echo EXE file: dist\GameReverser@zhaoyu18.exe
echo.
pause
