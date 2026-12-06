@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo Python nao encontrado no PATH. Instala Python 3.11+ e tenta outra vez.
    pause
    exit /b 1
)

python VersionFree.py
if errorlevel 1 pause
