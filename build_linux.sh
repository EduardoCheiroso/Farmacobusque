#!/usr/bin/env bash
# Rode na pasta do projeto, num Linux (de preferência o mais antigo que você quer atender).
# Requisitos: python3, python3-venv (ou .venv já preparada) e bibliotecas do Qt
# (libxcb-cursor0 libegl1 libgl1 libxkbcommon-x11-0).
set -e
cd "$(dirname "$0")"

if [ -x ".venv/bin/python" ] && [ -x ".venv/bin/pip" ]; then
  VENV_DIR=".venv"
else
  VENV_DIR=".venv-build"
  python3 -m venv "$VENV_DIR"
fi

# shellcheck disable=SC1090
source "$VENV_DIR/bin/activate"
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller

mkdir -p data

pyinstaller \
  --onedir \
  --noconfirm \
  --windowed \
  --name EnciclopediaMedicamentos \
  --paths . \
  --icon "assets/icons/icone-farmaco.png" \
  --add-data "data:data" \
  --add-data "assets:assets" \
  src/app/main.py

tar -czf EnciclopediaMedicamentos-linux.tar.gz -C dist EnciclopediaMedicamentos
echo
echo "Pronto: dist/EnciclopediaMedicamentos e EnciclopediaMedicamentos-linux.tar.gz"
