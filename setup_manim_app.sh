#!/bin/bash
set -e

echo "🚀 Starte Setup für Manim App auf macOS..."

# --- Homebrew installieren falls nicht vorhanden ---
if ! command -v brew &> /dev/null
then
    echo "📦 Homebrew wird installiert..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
else
    echo "✅ Homebrew ist bereits installiert"
fi

# --- Systemabhängigkeiten für Manim ---
echo "📦 Installiere ffmpeg, cairo, pango, pkg-config..."
brew install ffmpeg cairo pango pkg-config

# --- Python 3 (falls nicht vorhanden) ---
if ! command -v python3 &> /dev/null
then
    echo "📦 Installiere Python 3..."
    brew install python
else
    echo "✅ Python 3 ist bereits installiert"
fi

# --- Virtuelle Umgebung erstellen ---
echo "📦 Erstelle virtuelle Umgebung '.venv'..."
python3 -m venv .venv
source .venv/bin/activate

# --- pip aktualisieren ---
pip install --upgrade pip wheel setuptools

# --- Python-Abhängigkeiten ---
echo "📦 Installiere Python-Pakete..."
pip install manim PySide6 pyinstaller

echo "✅ Fertig! Starte deine Umgebung mit:"
echo "   source .venv/bin/activate"
echo ""
echo "👉 Zum Bauen der App benutze:"
echo "   pyinstaller --windowed --name 'ManimSVG' --icon=app_icon.icns manim_app.py"
