@echo off
title Moroccan Futsal – Website Server
echo.
echo  ==========================================
echo   Moroccan Futsal – Local Website Server
echo  ==========================================
echo.
echo  [i] السيرفر سيبدأ تلقائياً...
echo  [i] سيفتح المتصفح تلقائياً
echo  [i] اضغط Ctrl+C لإيقاف السيرفر
echo.
cd /d "%~dp0"
python server.py
pause
