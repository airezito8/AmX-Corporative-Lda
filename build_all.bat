@echo off
setlocal
cd /d "%~dp0"

echo === Compilar edicao Full ===
python -m PyInstaller --noconfirm AmXCorporativeLda.spec
if errorlevel 1 goto :fail

echo === Compilar edicao Free ===
python -m PyInstaller --noconfirm AmXFree.spec
if errorlevel 1 goto :fail

echo.
echo Build concluido. Executaveis em dist\
pause
exit /b 0

:fail
echo.
echo Build falhou. Ve o erro acima.
pause
exit /b 1
