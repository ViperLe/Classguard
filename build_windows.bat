@echo off
chcp 65001 >nul
title Dong goi ClassGuard thanh file .EXE doc lap cho Windows
echo ========================================================================
echo   DONG GOI CLASSGUARD THANH 2 FILE .EXE DOC LAP (WINDOWS)
echo   Nguoi dung khong can cai Python - chi can bam dup chuot de su dung!
echo ========================================================================
echo.

python -m pip install --upgrade pyinstaller
if errorlevel 1 (
    echo [LOI] Khong cai duoc PyInstaller. Kiem tra ket noi mang va Python!
    pause
    exit /b 1
)

echo [1/2] Dang dong goi ClassGuard_GiangVien.exe ...
python -m PyInstaller --noconfirm --onefile --windowed ^
    --name "ClassGuard_GiangVien" ^
    --collect-submodules classguard ^
    run_lecturer.py

echo [2/2] Dang dong goi ClassGuard_SinhVien.exe ...
python -m PyInstaller --noconfirm --onefile --windowed ^
    --name "ClassGuard_SinhVien" ^
    --collect-submodules classguard ^
    run_student.py

echo [3/3] Dang tao chu ky toan ven SHA-256 cho ban phat hanh Sinh Vien ...
python -c "from pathlib import Path; from classguard.integrity import compute_exe_release_digest; d=compute_exe_release_digest(Path('dist/ClassGuard_SinhVien.exe')); Path('dist/student_release_digest.txt').write_text(d, encoding='utf-8'); print('Release digest:', d)"

echo.
echo ========================================================================
echo   HOAN TAT! Hai file .exe nam trong thu muc: dist\
echo     - dist\ClassGuard_GiangVien.exe  (Gui cho thay/co giang vien)
echo     - dist\ClassGuard_SinhVien.exe   (Gui cho sinh vien cai dat)
echo.
echo   MEO BAO MAT NANG CAO (CHONG DICH NGUOC MA NGUON):
echo   Neu muon bien dich Python sang ma may C++ kho be khoa hon nua,
echo   chay:  pip install nuitka
echo          python -m nuitka --onefile --windows-disable-console run_student.py
echo ========================================================================
pause
