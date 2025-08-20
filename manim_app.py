#!/usr/bin/env python3
# manim_app.py
import sys
import os
import tempfile
import shutil
import glob
import subprocess
import shlex
import json
from pathlib import Path

from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget,
    QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QLineEdit, QTextEdit,
    QFileDialog, QProgressBar, QToolBar,
    QStatusBar, QDialog, QFormLayout, QMessageBox,
    QColorDialog, QComboBox
)
from PySide6.QtGui import QIcon, QAction, QFontDatabase
from PySide6.QtCore import Qt, QThread, Signal, QSettings


# --- Helper functions ---
def find_executable(name: str):
    """Finds the path to a given executable."""
    from shutil import which
    exe = which(name)
    if exe:
        return exe
    venv_paths = [
        os.path.join(sys.prefix, "bin", name),
        os.path.join(sys.exec_prefix, "bin", name),
        os.path.expanduser(f"~/.local/bin/{name}")
    ]
    for p in venv_paths:
        if os.path.exists(p) and os.access(p, os.X_OK):
            return p
    return None


# --- Render Worker ---
class RenderWorker(QThread):
    """Worker thread for rendering Manim animation."""
    progress = Signal(int)
    finished = Signal(bool)
    log = Signal(str)

    def __init__(self, svg_path, title, save_path, bg_color, text_color, font, settings):
        super().__init__()
        self.svg_path = svg_path
        self.title = title
        self.save_path = save_path
        self.bg_color = bg_color
        self.text_color = text_color
        self.font = font
        self.settings = settings

    def run(self):
        workdir = None
        try:
            workdir = tempfile.mkdtemp(prefix="manim_app_")
            self.log.emit(f"Arbeitsverzeichnis: {workdir}")

            # Create temporary Manim script
            script_path = os.path.join(workdir, "temp_scene.py")
            title_literal = json.dumps(self.title)
            svg_literal = self.svg_path.replace("\\", "\\\\")
            bg_literal = self.bg_color
            text_color_literal = self.text_color
            font_literal = self.font

            script_content = f'''from manim import *

class TempScene(Scene):
    def construct(self):
        self.camera.background_color = "{bg_literal}"

        # 1. Finales SVG-Objekt mit Originalfarben laden
        svg_final = SVGMobject(r"{svg_literal}")

        # SVG skalieren, falls es zu groß ist
        if svg_final.get_width() > 10:
            svg_final.width = 10
        if svg_final.get_height() > 6:
            svg_final.height = 6

        # 2. Eine Kopie für die "Zeichnen"-Animation erstellen
        svg_trace = svg_final.copy()
        svg_trace.set_stroke(color="{text_color_literal}", width=2)
        svg_trace.set_fill(opacity=0)

        # Text-Objekt erstellen und unter dem finalen SVG platzieren
        text = Text({title_literal}, font="{font_literal}", color="{text_color_literal}").next_to(svg_final, DOWN)

        # Das finale SVG und den Text gruppieren und zentrieren
        final_group = VGroup(svg_final, text).move_to(ORIGIN)

        # Die "Zeichnen"-Version des SVGs an dieselbe Position wie das finale SVG verschieben
        svg_trace.move_to(svg_final.get_center())

        # 3. Animation in zwei Schritten
        # Zuerst die Kontur und den Text schreiben
        self.play(Write(svg_trace, run_time=2), Write(text))

        # Dann die gezeichnete Kontur in das finale, farbige SVG umwandeln
        self.play(ReplacementTransform(svg_trace, svg_final))

        # Kurze Pause am Ende
        self.wait(2)
'''

            with open(script_path, "w", encoding="utf-8") as f:
                f.write(script_content)
            self.log.emit("Temp-Manim-Skript geschrieben.")

            # Manim executable
            manim_exec = self.settings.value("manim_exec", "") or find_executable("manim")
            if not manim_exec:
                self.log.emit("Fehler: Manim-Executable nicht gefunden. Bitte Pfad in den Einstellungen festlegen.")
                self.finished.emit(False)
                return

            cmd = f'{shlex.quote(manim_exec)} {shlex.quote(script_path)} TempScene -qm --format=mp4'
            self.log.emit(f"Starte manim CLI: {cmd}")

            proc = subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    cwd=workdir)
            for line in proc.stdout:
                self.log.emit(line.rstrip())
            proc.wait()

            if proc.returncode != 0:
                self.log.emit(f"manim beendet mit Code {proc.returncode}")
                self.finished.emit(False)
                return

            self.progress.emit(80)

            # Find the output file
            mp4_files = glob.glob(os.path.join(workdir, "media", "videos", "**", "*.mp4"), recursive=True)
            if not mp4_files:
                mp4_files = glob.glob(os.path.join(workdir, "videos", "**", "*.mp4"), recursive=True)

            if mp4_files:
                os.makedirs(os.path.dirname(self.save_path), exist_ok=True)
                shutil.move(mp4_files[0], self.save_path)
                self.log.emit(f"✅ Datei gespeichert: {self.save_path}")
                self.progress.emit(100)
                self.finished.emit(True)
            else:
                self.log.emit("⚠️ Kein Output-mp4 gefunden.")
                self.finished.emit(False)

        except Exception as e:
            import traceback
            self.log.emit(f"Fehler: {e}\n{traceback.format_exc()}")
            self.finished.emit(False)
        finally:
            if workdir:
                try:
                    shutil.rmtree(workdir)
                except Exception:
                    pass


# --- Settings Dialog ---
class SettingsDialog(QDialog):
    """Dialog for application settings."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Einstellungen")
        self.setMinimumWidth(480)
        self.settings = QSettings("me", "manim_renderer")

        layout = QFormLayout(self)
        self.manim_exec = QLineEdit(self.settings.value("manim_exec", ""))
        self.manim_exec.setPlaceholderText("Manim-Executable (z.B. manim.exe)")
        browse = QPushButton("Durchsuchen")
        browse.clicked.connect(self.browse_manim)
        h = QHBoxLayout();
        h.addWidget(self.manim_exec);
        h.addWidget(browse)
        layout.addRow("Pfad zu manim:", h)

        btn_save = QPushButton("Speichern")
        btn_save.clicked.connect(self.save)
        layout.addRow(btn_save)

    def browse_manim(self):
        p, _ = QFileDialog.getOpenFileName(self, "Manim auswählen", "", "")
        if p: self.manim_exec.setText(p)

    def save(self):
        self.settings.setValue("manim_exec", self.manim_exec.text())
        self.accept()


# --- Main Window ---
class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Manim SVG + Text Renderer")
        if os.path.exists("app_icon.icns"):
            self.setWindowIcon(QIcon("app_icon.icns"))

        self.settings = QSettings("me", "manim_renderer")
        central = QWidget()
        self.setCentralWidget(central)
        v = QVBoxLayout();
        central.setLayout(v)

        toolbar = QToolBar()
        self.addToolBar(toolbar)
        act_open = QAction("SVG öffnen", self);
        act_open.triggered.connect(self.open_svg);
        toolbar.addAction(act_open)
        act_settings = QAction("Einstellungen", self);
        act_settings.triggered.connect(self.open_settings);
        toolbar.addAction(act_settings)

        self.status = QLabel("Bereit");
        v.addWidget(self.status)
        self.drop_area = QLabel("SVG hierher ziehen oder 'SVG öffnen' klicken")
        self.drop_area.setMinimumHeight(140);
        self.drop_area.setAlignment(Qt.AlignCenter)
        self.drop_area.setStyleSheet("""
            QLabel {
                border: 2px dashed #4b4b4b;
                border-radius: 10px;
                background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #1e1e1e, stop:1 #151515);
                color: #dddddd;
                font-size: 14px;
                padding: 12px;
            }
        """);
        self.drop_area.setAcceptDrops(True);
        v.addWidget(self.drop_area)

        h_svg = QHBoxLayout()
        self.svg_line = QLineEdit();
        self.svg_line.setReadOnly(True);
        h_svg.addWidget(self.svg_line)
        btn_svg = QPushButton("SVG wählen");
        btn_svg.clicked.connect(self.open_svg);
        h_svg.addWidget(btn_svg)
        v.addLayout(h_svg)

        self.title_entry = QLineEdit();
        self.title_entry.setPlaceholderText("Titel eingeben");
        v.addWidget(self.title_entry)

        h_opts = QHBoxLayout()
        self.bg_color_button = QPushButton("Hintergrundfarbe");
        self.bg_color_button.clicked.connect(self.choose_bg_color);
        h_opts.addWidget(self.bg_color_button)
        self.bg_color = "#000000"
        self.text_color_button = QPushButton("Textfarbe");
        self.text_color_button.clicked.connect(self.choose_text_color);
        h_opts.addWidget(self.text_color_button)
        self.text_color = "#FFFFFF"

        h_font = QHBoxLayout();
        h_font.addWidget(QLabel("Schriftart:"))
        self.font_dropdown = QComboBox();
        fonts = QFontDatabase().families();
        [self.font_dropdown.addItem(f) for f in sorted(list(fonts))];
        h_font.addWidget(self.font_dropdown)
        h_opts.addLayout(h_font)
        v.addLayout(h_opts)

        h_save = QHBoxLayout()
        self.save_line = QLineEdit();
        self.save_line.setReadOnly(True);
        h_save.addWidget(self.save_line)
        btn_save = QPushButton("Speicherort wählen");
        btn_save.clicked.connect(self.choose_save);
        h_save.addWidget(btn_save)
        v.addLayout(h_save)

        h_run = QHBoxLayout()
        self.render_btn = QPushButton("Rendern");
        self.render_btn.clicked.connect(self.on_render);
        h_run.addWidget(self.render_btn)
        self.progress = QProgressBar();
        self.progress.setValue(0);
        h_run.addWidget(self.progress)
        v.addLayout(h_run)

        self.log_output = QTextEdit();
        self.log_output.setReadOnly(True);
        self.log_output.setStyleSheet("background: #0b0b0b; color: #8cff7f;");
        v.addWidget(self.log_output)
        self.statusbar = QStatusBar();
        self.setStatusBar(self.statusbar)

        self.svg_path = None;
        self.save_path = None;
        self.worker = None
        self.check_dependencies()

    def dragEnterEvent(self, event):
        event.acceptProposedAction() if event.mimeData().hasUrls() else None

    def dropEvent(self, event):
        [self.load_svg(url.toLocalFile()) for url in event.mimeData().urls() if
         url.toLocalFile().lower().endswith(".svg")]

    def open_svg(self):
        p, _ = QFileDialog.getOpenFileName(self, "SVG auswählen", "", "SVG Dateien (*.svg)")
        if p: self.load_svg(p)

    def load_svg(self, path):
        self.svg_path = path
        self.svg_line.setText(path)
        self.status.setText(f"SVG geladen: {Path(path).name}")
        self.log(f"SVG: {path}")

    def choose_save(self):
        p, _ = QFileDialog.getSaveFileName(self, "Speicherort wählen", "", "Video Datei (*.mp4)")
        if p: self.save_path = p; self.save_line.setText(p); self.status.setText(f"Speicherort: {p}")

    def choose_bg_color(self):
        color = QColorDialog.getColor()
        if color.isValid(): self.bg_color = color.name().upper(); self.log(f"Hintergrundfarbe: {self.bg_color}")

    def choose_text_color(self):
        color = QColorDialog.getColor()
        if color.isValid(): self.text_color = color.name().upper(); self.log(f"Textfarbe: {self.text_color}")

    def on_render(self):
        if not self.svg_path or not self.save_path:
            QMessageBox.warning(self, "Fehler", "SVG und Speicherort wählen");
            return
        title = self.title_entry.text() or ""
        font = self.font_dropdown.currentText() or "Arial"
        self.render_btn.setEnabled(False);
        self.progress.setValue(0);
        self.log("Starte Render-Worker...")
        self.worker = RenderWorker(self.svg_path, title, self.save_path, self.bg_color, self.text_color, font,
                                   self.settings)
        self.worker.progress.connect(self.progress.setValue)
        self.worker.log.connect(self.log)
        self.worker.finished.connect(self.render_finished)
        self.worker.start()
        self.status.setText("Rendering läuft...")

    def render_finished(self, ok: bool):
        self.render_btn.setEnabled(True)
        if ok:
            self.status.setText(f"Rendering abgeschlossen ✅ {self.save_path}");
            self.log(f"Fertig: {self.save_path}")
        else:
            self.status.setText("Fehler beim Rendern ❌")
        self.progress.setValue(0)

    def log(self, text: str):
        self.log_output.append(text);
        self.statusbar.showMessage(text, 5000)

    def open_settings(self):
        SettingsDialog(self).exec();
        self.check_dependencies()

    def check_dependencies(self):
        manim_exec = self.settings.value("manim_exec", "") or find_executable("manim")
        ffmpeg_exec = find_executable("ffmpeg")
        self.log(f"manim: {manim_exec or 'nicht gefunden'}")
        self.log(f"ffmpeg: {ffmpeg_exec or 'nicht gefunden'}")


# --- Main ---
def main():
    app = QApplication(sys.argv)
    app.setOrganizationName("me");
    app.setApplicationName("manim_renderer")
    w = MainWindow();
    w.resize(960, 700);
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()