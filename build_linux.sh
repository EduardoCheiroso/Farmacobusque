#!/usr/bin/env bash
# Rode na pasta do projeto, num Linux (de preferência o mais antigo que você quer atender).
# Requisitos: python3, python3-venv e as bibliotecas do Qt (libxcb-cursor0 libegl1 libgl1 libxkbcommon-x11-0).
# Ajuste o ponto de entrada (src/app/main.py) se o projeto usar outro nome.
set -e
cd "$(dirname "$0")"
python3 -m venv .venv-build
source .venv-build/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
pyinstaller --noconfirm --windowed --name EnciclopediaMedicamentos --add-data "data:data" src/app/main.py
tar -czf EnciclopediaMedicamentos-linux.tar.gz -C dist EnciclopediaMedicamentos
echo
echo "Pronto: dist/EnciclopediaMedicamentos e EnciclopediaMedicamentos-linux.tar.gz"
