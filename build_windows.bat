@echo off
REM Rode este arquivo uma vez, no Windows, na pasta do projeto.
REM Requisitos: Python 3.11+ instalado com "Add Python to PATH".
REM Ajuste o ponto de entrada (src\app\main.py) se o projeto usar outro nome.
setlocal
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Instale o Python 3.11 ou superior em python.org e marque "Add Python to PATH".
  pause
  exit /b 1
)
python -m venv .venv-build
call .venv-build\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --name EnciclopediaMedicamentos --add-data "data;data" src\app\main.py
echo.
echo Pronto. O programa esta em dist\EnciclopediaMedicamentos
pause
