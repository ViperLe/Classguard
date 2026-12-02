@echo off
chcp 65001 >nul
title ClassGuard - Giang Vien
echo Dang mo Bang Dieu Khien Giang Vien ClassGuard...
python "%~dp0run_lecturer.py"
if errorlevel 1 (
    echo.
    echo [LOI] Khong tim thay Python. Vui long cai Python 3.9+ tu python.org hoac dung ban .exe!
    pause
)
