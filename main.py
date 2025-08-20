import sys
import os
import tempfile
import shutil
import glob
from PySide6.QtWidgets import (
    QApplication, QWidget, QLabel, QPushButton, QLineEdit,
    QFileDialog, QVBoxLayout, QProgressBar, QTextEdit
)
from PySide6.QtCore import Qt, QThread, Signal

# Manim API
from manim import config, tempconfig, Scene, SVGMobject, Text, Write


class AutoScene(Scene):
    def __init__(self, svg_path, title, **kwargs):
        self.svg_path = svg_path
        self.title = title
        super().__init__(**kwargs)

    def construct(self):
        m = SVGMobject(self.svg_path).shift(1.5 * self.camera.frame_height * 0.25 * UP)
        t = Text(self.title).next_to(m, DOWN)
        self.play(Write(m, run_time=2), Write(t))
        self.wait(2)


class RenderWorker(QThread):
    progress = Signal(int)
    finished = Signal(bool)
    log = Signal(str)

    def __init__(self, svg_path, title, save_path):
        super().__init__()
        self.svg_path = svg_path
        self.title = title
        self.save_path = save_path

    def run(self):
        try:
            # Temporärer Ordner
            workdir = tempfile.mkdtemp(prefix="manim_app_")
            self.log.emit(f"Arbeitsverzeichnis: {workdir}")

            # Konfiguration für Manim
            with tempconfig({"quality": "k", "media_dir": workdir}):
                scene = AutoScene(self.svg_path, self.title)
                scene.render()
                self.progress.emit(80)

            # Video-Datei suchen
            mp4_files = glob.glob(os.path.join(workdir, "videos", "**", "*.mp4"), recursive=True)

            if mp4_files:
                shutil.move(mp4_files[0], self.save_path)
                self.log.emit(f"✅ Datei gespeichert unter: {self.save_path}")
            else:
                self.log.emit("⚠️ Kein Output gefunden!")

            self.progress.emit(100)
            self.finished.emit(True)

        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self.log.emit(f"Fehler: {e}\n{tb}")
            self.finished.emit(False)


class ManimApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Manim SVG Renderer")
        self.setGeometry(200, 200, 600, 500)

        self.svg_path = None
        self.save_path = None

        layout = QVBoxLayout()

        self.status_label = QLabel("Bereit")
        self.status_label.setStyleSheet("color: white; font-weight: bold;")
        layout.addWidget(self.status_label)

        self.svg_button = QPushButton("SVG auswählen")
        self.svg_button.clicked.connect(self.load_svg)
        layout.addWidget(self.svg_button)

        self.title_entry = QLineEdit()
        self.title_entry.setPlaceholderText("Titel eingeben")
        layout.addWidget(self.title_entry)

        self.save_button = QPushButton("Speicherort wählen")
        self.save_button.clicked.connect(self.choose_save)
        layout.addWidget(self.save_button)

        self.render_button = QPushButton("Rendern")
        self.render_button.clicked.connect(self.render)
        layout.addWidget(self.render_button)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        layout.addWidget(self.progress_bar)

        self.log_output = QTextEdit()
        self.log_output.setReadOnly(True)
        self.log_output.setStyleSheet("background-color: black; color: lime;")
        layout.addWidget(self.log_output)

        self.setLayout(layout)

    def load_svg(self):
        self.svg_path, _ = QFileDialog.getOpenFileName(self, "SVG auswählen", "", "SVG Dateien (*.svg)")
        if self.svg_path:
            self.status_label.setText(f"SVG geladen: {os.path.basename(self.svg_path)}")

    def choose_save(self):
        self.save_path, _ = QFileDialog.getSaveFileName(self, "Speicherort wählen", "", "Video Datei (*.mp4)")
        if self.save_path:
            self.status_label.setText(f"Speicherort: {self.save_path}")

    def render(self):
        if not self.svg_path or not self.save_path:
            self.status_label.setText("Bitte SVG und Speicherort wählen!")
            return

        title = self.title_entry.text() or "Titel"
        self.render_button.setEnabled(False)

        self.worker = RenderWorker(self.svg_path, title, self.save_path)
        self.worker.progress.connect(self.progress_bar.setValue)
        self.worker.finished.connect(self.render_finished)
        self.worker.log.connect(self.append_log)
        self.worker.start()
        self.status_label.setText("Rendering läuft...")

    def render_finished(self, success):
        self.render_button.setEnabled(True)
        if success:
            self.status_label.setText(f"Rendering abgeschlossen ✅\nGespeichert unter: {self.save_path}")
        else:
            self.status_label.setText("Fehler beim Rendern ❌")
        self.progress_bar.setValue(0)

    def append_log(self, text):
        self.log_output.append(text)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ManimApp()
    window.show()
    sys.exit(app.exec())
