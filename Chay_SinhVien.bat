@echo off
chcp 65001 >nul
title ClassGuard - Sinh Vien
echo Dang mo ung dung ClassGuard Sinh Vien...
pythonw "%~dp0run_student.py"
if errorlevel 1 (
    python "%~dp0run_student.py"
    pause
)
