#!/bin/bash
set -e

echo "🚀 Baue Manim App mit PyInstaller..."

source .venv/bin/activate

pyinstaller \
  --windowed \
  --onedir \
  --name "ManimSVG" \
  --icon=AppIcon.icns \
  --add-data "$(python3 -c 'import PySide6; import os; print(os.path.join(os.path.dirname(PySide6.__file__), "Qt", "plugins", "platforms"))'):PySide6/Qt/plugins/platforms" \
  --hidden-import PySide6.QtCore \
  --hidden-import PySide6.QtGui \
  --hidden-import PySide6.QtWidgets \
  --hidden-import PySide6.QtSvg \
  manim_app.py

echo "✅ Fertig! Starte mit:"
echo "   open dist/ManimSVG.app"
