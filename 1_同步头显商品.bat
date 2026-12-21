@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 欢乐店铺 PC - 同步头显商品
"D:\soft\AI_soft\python312\python.exe" 同步头显商品.py
echo.
pause
