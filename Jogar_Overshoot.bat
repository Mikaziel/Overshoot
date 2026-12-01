@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    py -3 -m venv .venv
    if errorlevel 1 goto error
)
.venv\Scripts\python.exe -c "import pygame" >nul 2>&1
if errorlevel 1 (
    .venv\Scripts\python.exe -m pip install -r requirements.txt
    if errorlevel 1 goto error
)
.venv\Scripts\python.exe main.py
if errorlevel 1 goto error
exit /b 0
:error
echo Nao foi possivel iniciar Overshoot. Veja a mensagem acima e o README.md.
pause
exit /b 1
