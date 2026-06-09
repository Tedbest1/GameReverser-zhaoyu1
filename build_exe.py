"""Build script — run this on Windows to create GameReverser@zhaoyu18.exe"""
import PyInstaller.__main__
import os

here = os.path.dirname(os.path.abspath(__file__))

PyInstaller.__main__.run([
    os.path.join(here, "main.py"),
    "--name", "GameReverser@zhaoyu18",
    "--onefile",
    "--windowed",  # No console window (GUI app)
    "--add-data", f"{os.path.join(here, 'src')}:src",
    "--hidden-import", "PyQt5",
    "--hidden-import", "PyQt5.QtWidgets",
    "--hidden-import", "PyQt5.QtCore",
    "--hidden-import", "PyQt5.QtGui",
    "--hidden-import", "websockets",
    "--hidden-import", "PIL",
    "--icon", "NONE",
    "--clean",
])
