@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 乐铺XR - 电脑当服务器
start "" cmd /c "timeout /t 3 >nul & start http://127.0.0.1:8765/admin"
"D:\soft\AI_soft\python312\python.exe" 店主模式.py
echo.
pause
