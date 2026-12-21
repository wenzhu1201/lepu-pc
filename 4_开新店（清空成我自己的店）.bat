@echo off
chcp 65001 >nul
cd /d "%~dp0"
title 欢乐店铺 PC - 开一间我自己的新店
echo.
echo  这一步会把商品清空（旧模型先备份，不删除），换成你自己的店。
echo.
"D:\soft\AI_soft\python312\python.exe" 开新店.py
echo.
pause
