#!/usr/bin/env python3
"""GameReverser@zhaoyu18 — H5游戏通用逆向工具"""
import sys
import os

# Ensure src is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.gui.app import run_app

if __name__ == "__main__":
    run_app()
