#!/usr/bin/env bash
set -eu
cd -- "$(dirname -- "$0")"
python3 -c 'import tkinter; from PIL import Image, ImageTk' || { echo 'Dependências ausentes. Consulte README.md. Nenhuma alteração realizada.'; exit 1; }
exec python3 studio.py
