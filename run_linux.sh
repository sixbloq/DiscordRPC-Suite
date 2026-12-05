#!/usr/bin/env bash
cd "$(dirname "$0")" || exit 1

if ! command -v python3 >/dev/null; then
  echo "Falta python3. Instalalo con tu gestor de paquetes."
  exit 1
fi

if ! python3 -c "import tkinter" 2>/dev/null; then
  echo "Falta tkinter (necesario para la interfaz). Instalalo con:"
  echo "  Debian/Ubuntu: sudo apt install python3-tk"
  echo "  Fedora:        sudo dnf install python3-tkinter"
  echo "  Arch:          sudo pacman -S tk"
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "Creando entorno virtual (solo la primera vez)..."
  python3 -m venv .venv || { echo "Falta el modulo venv (Debian/Ubuntu: sudo apt install python3-venv)"; exit 1; }
fi

if [ ! -f .venv/.deps3 ]; then
  echo "Instalando dependencias..."
  .venv/bin/pip install --quiet -r requirements.txt || { echo "No se pudieron instalar las dependencias. Revisa tu conexion."; exit 1; }
  touch .venv/.deps3
fi

nohup .venv/bin/python gui.py >/dev/null 2>&1 &
