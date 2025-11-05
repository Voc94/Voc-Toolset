# Inspiration:
# - https://www.pythonguis.com/tutorials/pyside6-qprocess-external-programs/  # Using QProcess in PySide6
# - https://www.bogotobogo.com/Qt/Qt5_QProcess_QFileDialog_QTextEdit_FFmpeg.php  # FFmpeg converter via QProcess
from __future__ import annotations

import sys
from pathlib import Path
from typing import List, Optional

# --- Make the tool folder importable (for ffmpeg_utils import) ---
TOOL_DIR = Path(__file__).resolve().parent
if str(TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(TOOL_DIR))

# Qt
from PySide6.QtCore import QProcess, Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTextEdit, QComboBox, QSpinBox, QMessageBox, QVBoxLayout
)

# Our local module
from ffmpeg_utils import ensure_ffmpeg


# ---------------- COMMAND BUILDER ----------------

VIDEO_CODECS = {
    "H.264 (libx264)": ("libx264", [
        "ultrafast", "superfast", "veryfast", "faster", "fast",
        "medium", "slow", "slower", "veryslow"
    ]),
    "H.265 (libx265)": ("libx265", [
        "ultrafast", "superfast", "veryfast", "faster", "fast",
        "medium", "slow", "slower", "veryslow"
    ]),
    "Copy (stream copy)": ("copy", []),
}

RES_CHOICES = {
    "Original": None,
    "1080p (1920x1080)": 1920,
    "720p (1280x720)": 1280,
    "480p (854x480)": 854,
    "Custom width…": "custom",
}

FPS_CHOICES = ["Original", "60", "30"]

AUDIO_CODECS = {
    "AAC (aac)": ("aac", ["96k", "128k", "160k", "192k", "256k", "320k"]),
    "Copy": ("copy", []),
    "None (mute)": ("none", []),
}

CONTAINERS = ["mp4", "mkv", "mov", "webm"]


def build_ffmpeg_command(
    ffmpeg_bin: str,
    input_path: Path,
    output_path: Path,
    vcodec_key: str,
    crf: int,
    preset: str,
    scale_choice,
    custom_width: Optional[int],
    fps_choice: str,
    acodec_key: str,
    abitrate: Optional[str]
) -> List[str]:

    vcodec, presets = VIDEO_CODECS[vcodec_key]
    acodec, _ = AUDIO_CODECS[acodec_key]

    args = [ffmpeg_bin, "-y", "-hide_banner", "-stats", "-i", str(input_path)]

    # Video codec
    if vcodec == "copy":
        args += ["-c:v", "copy"]
    else:
        args += ["-c:v", vcodec, "-crf", str(crf)]
        if presets and preset:
            args += ["-preset", preset]

    # Resolution
    if scale_choice == "custom" and custom_width:
        args += ["-vf", f"scale={custom_width}:-2"]
    elif isinstance(scale_choice, int):
        args += ["-vf", f"scale={scale_choice}:-2"]

    # FPS
    if fps_choice != "Original":
        args += ["-r", fps_choice]

    # Audio
    if acodec == "none":
        args += ["-an"]
    elif acodec == "copy":
        args += ["-c:a", "copy"]
    else:
        args += ["-c:a", acodec]
        if abitrate:
            args += ["-b:a", abitrate]

    args += [str(output_path)]
    return args


# ---------------- GUI ----------------

class SimpleFFmpegDialog(QDialog):
    def __init__(self, ffmpeg_path: str, parent=None):
        super().__init__(parent)
        self.ffmpeg = ffmpeg_path

        self.setWindowTitle("Video Converter")
        self.setMinimumSize(760, 520)

        g = QGridLayout(self)
        r = 0

        if not self.ffmpeg:
            QMessageBox.warning(
                self, "FFmpeg not found",
                "Could not auto-install FFmpeg.\nYou may continue, but conversion will fail."
            )

        # Input
        g.addWidget(QLabel("Input video:"), r, 0)
        self.in_edit = QLineEdit()
        self.in_btn = QPushButton("Browse…")
        self.in_btn.clicked.connect(self._pick_input)
        g.addWidget(self.in_edit, r, 1)
        g.addWidget(self.in_btn, r, 2)
        r += 1

        # Output
        g.addWidget(QLabel("Output file:"), r, 0)
        self.out_edit = QLineEdit()
        self.out_btn = QPushButton("Choose…")
        self.out_btn.clicked.connect(self._pick_output)
        g.addWidget(self.out_edit, r, 1)
        g.addWidget(self.out_btn, r, 2)
        r += 1

        # Container
        g.addWidget(QLabel("Container:"), r, 0)
        self.container = QComboBox()
        self.container.addItems(CONTAINERS)
        self.container.currentTextChanged.connect(self._sync_output_suffix)
        g.addWidget(self.container, r, 1)
        r += 1

        # Video codec
        g.addWidget(QLabel("Video codec:"), r, 0)
        self.vcodec = QComboBox()
        self.vcodec.addItems(VIDEO_CODECS.keys())
        self.vcodec.currentTextChanged.connect(self._vcodec_changed)
        g.addWidget(self.vcodec, r, 1)
        r += 1

        # CRF + Preset
        g.addWidget(QLabel("Quality (CRF):"), r, 0)
        self.crf = QSpinBox()
        self.crf.setRange(0, 51)
        self.crf.setValue(23)
        g.addWidget(self.crf, r, 1)

        g.addWidget(QLabel("Preset:"), r, 2)
        self.preset = QComboBox()
        self.preset.addItems(VIDEO_CODECS["H.264 (libx264)"][1])
        self.preset.setCurrentText("medium")
        g.addWidget(self.preset, r, 3)
        r += 1

        # Resolution
        g.addWidget(QLabel("Resolution:"), r, 0)
        self.res = QComboBox()
        self.res.addItems(RES_CHOICES.keys())
        self.res.currentTextChanged.connect(self._res_changed)
        g.addWidget(self.res, r, 1)

        g.addWidget(QLabel("Custom width:"), r, 2)
        self.custom_w = QSpinBox()
        self.custom_w.setRange(64, 8192)
        self.custom_w.setEnabled(False)
        g.addWidget(self.custom_w, r, 3)
        r += 1

        # FPS
        g.addWidget(QLabel("FPS:"), r, 0)
        self.fps = QComboBox()
        self.fps.addItems(FPS_CHOICES)
        g.addWidget(self.fps, r, 1)
        r += 1

        # Audio
        g.addWidget(QLabel("Audio codec:"), r, 0)
        self.acodec = QComboBox()
        self.acodec.addItems(AUDIO_CODECS.keys())
        self.acodec.currentTextChanged.connect(self._acodec_changed)
        g.addWidget(self.acodec, r, 1)

        g.addWidget(QLabel("Audio bitrate:"), r, 2)
        self.abitrate = QComboBox()
        self._reload_abitrates()
        g.addWidget(self.abitrate, r, 3)
        r += 1

        # Output log
        g.addWidget(QLabel("Command preview & output:"), r, 0, 1, 4)
        r += 1
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(180)
        g.addWidget(self.log, r, 0, 1, 4)
        r += 1

        # Buttons
        row = QHBoxLayout()
        self.run_btn = QPushButton("Convert")
        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        row.addStretch(1)
        row.addWidget(self.run_btn)
        row.addWidget(self.stop_btn)
        g.addLayout(row, r, 0, 1, 4)
        r += 1

        # Process
        self.proc: Optional[QProcess] = None
        self.run_btn.clicked.connect(self._run)
        self.stop_btn.clicked.connect(self._stop)

        # Live preview updates
        widgets = [
            self.in_edit, self.out_edit, self.container, self.vcodec, self.crf,
            self.preset, self.res, self.custom_w, self.fps, self.acodec, self.abitrate
        ]
        for w in widgets:
            if hasattr(w, "textChanged"):
                w.textChanged.connect(self._preview)
            if hasattr(w, "currentTextChanged"):
                w.currentTextChanged.connect(self._preview)
            if hasattr(w, "valueChanged"):
                w.valueChanged.connect(self._preview)

        self._preview()

    # ---------------- Helper Methods ----------------

    def _pick_input(self):
        p = QFileDialog.getOpenFileName(self, "Choose input video", "", "Video files (*)")[0]
        if p:
            self.in_edit.setText(p)
            ext = "." + self.container.currentText()
            self.out_edit.setText(str(Path(p).with_suffix(ext)))
            self._preview()

    def _pick_output(self):
        ext = self.container.currentText()
        p = QFileDialog.getSaveFileName(self, "Choose output", "", f"{ext.upper()} (*.{ext})")[0]
        if p:
            if not p.lower().endswith("." + ext):
                p += "." + ext
            self.out_edit.setText(p)
            self._preview()

    def _sync_output_suffix(self, _):
        out = self.out_edit.text().strip()
        if out:
            self.out_edit.setText(str(Path(out).with_suffix("." + self.container.currentText())))
        self._preview()

    def _vcodec_changed(self, text):
        vcodec, presets = VIDEO_CODECS[text]
        is_copy = (vcodec == "copy")
        self.crf.setEnabled(not is_copy)
        self.preset.setEnabled(not is_copy)
        self.preset.clear()
        if presets:
            self.preset.addItems(presets)
            if "medium" in presets:
                self.preset.setCurrentText("medium")
        self._preview()

    def _res_changed(self, text):
        self.custom_w.setEnabled(RES_CHOICES[text] == "custom")
        self._preview()

    def _acodec_changed(self, _):
        self._reload_abitrates()
        self._preview()

    def _reload_abitrates(self):
        self.abitrate.clear()
        acodec_key = self.acodec.currentText()
        _, arr = AUDIO_CODECS[acodec_key]
        if arr:
            self.abitrate.addItems(arr)
            self.abitrate.setEnabled(True)
        else:
            self.abitrate.setEnabled(False)

    def _gather(self):
        in_path = Path(self.in_edit.text()) if self.in_edit.text().strip() else None
        out_text = self.out_edit.text().strip()
        out_path = Path(out_text) if out_text else None

        vcodec_key = self.vcodec.currentText()
        scale_choice = RES_CHOICES[self.res.currentText()]
        custom_width = self.custom_w.value() if scale_choice == "custom" else None
        fps_choice = self.fps.currentText()
        acodec_key = self.acodec.currentText()
        abitrate = self.abitrate.currentText() if self.abitrate.isEnabled() else None

        return in_path, out_path, vcodec_key, self.crf.value(), \
               self.preset.currentText(), scale_choice, custom_width, \
               fps_choice, acodec_key, abitrate

    def _preview(self):
        if not self.ffmpeg:
            self.log.setPlainText("ffmpeg not available (install failed).")
            return

        in_path, out_path, vcodec_key, crf, preset, scale_choice, \
            custom_w, fps_choice, acodec_key, abitrate = self._gather()

        if not in_path or not out_path:
            self.log.setPlainText("Select input + output to preview command.")
            return

        cmd = build_ffmpeg_command(
            self.ffmpeg, in_path, out_path, vcodec_key, crf, preset,
            scale_choice, custom_w, fps_choice, acodec_key, abitrate
        )

        shown = " ".join(
            f"\"{c}\"" if " " in c and not c.startswith("-") else c for c in cmd
        )
        self.log.setPlainText(shown)

    def _run(self):
        if self.proc and self.proc.state() != QProcess.NotRunning:
            return  # already running; ignore double-clicks

        if not self.ffmpeg:
            QMessageBox.critical(
                self, "FFmpeg missing",
                "FFmpeg is not available. Automatic installation failed."
            )
            return

        in_path, out_path, vcodec_key, crf, preset, scale_choice, \
            custom_w, fps_choice, acodec_key, abitrate = self._gather()

        if not in_path or not in_path.exists():
            QMessageBox.warning(self, "Missing input", "Select a valid input video.")
            return
        if not out_path:
            QMessageBox.warning(self, "Missing output", "Select an output file.")
            return

        cmd = build_ffmpeg_command(
            self.ffmpeg, in_path, out_path, vcodec_key, crf,
            preset, scale_choice, custom_w, fps_choice,
            acodec_key, abitrate
        )

        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.MergedChannels)
        self.proc.readyRead.connect(self._on_log)
        self.proc.finished.connect(self._on_finish)
        self.proc.errorOccurred.connect(lambda _: self._append("\n❌ Failed to start.\n"))

        self.run_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)

        self._append("$ " + " ".join(cmd) + "\n")
        self.proc.start(cmd[0], cmd[1:])

    def _stop(self):
        if self.proc and self.proc.state() != QProcess.NotRunning:
            self.proc.kill()
            self._append("\n⛔ Terminated.\n")
        self.proc = None
        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def _on_log(self):
        if not self.proc:
            return
        raw = bytes(self.proc.readAll()).decode(errors="ignore")
        self._append(raw)

    def _on_finish(self, code, _):
        if code == 0:
            self._append("\n✔ Done.\n")
        else:
            self._append(f"\n❌ ffmpeg exited with code {code}\n")
        self.proc = None
        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)

    def _append(self, text):
        # FIX: use the class enum, not an attribute on the instance cursor
        self.log.moveCursor(QTextCursor.End)
        self.log.insertPlainText(text)
        self.log.ensureCursorVisible()


# ---------------- Splash "checking ffmpeg" dialog ----------------

def wait_dialog(text="Please wait…"):
    dlg = QDialog()
    dlg.setWindowTitle("Preparing Video Converter")
    dlg.setWindowFlags(Qt.Dialog | Qt.WindowTitleHint | Qt.CustomizeWindowHint)
    dlg.setModal(True)

    v = QVBoxLayout(dlg)
    label = QLabel(text)
    label.setAlignment(Qt.AlignCenter)
    v.addWidget(label)

    dlg.setFixedSize(320, 120)
    return dlg


def ensure_with_dialog():
    dlg = wait_dialog("Checking FFmpeg…")
    dlg.show()
    QApplication.processEvents()

    result = ensure_ffmpeg()

    dlg.close()
    return result


# ---------------- Entry Point ----------------

def main():
    app = QApplication(sys.argv)

    ff = ensure_with_dialog()

    if not ff:
        QMessageBox.critical(
            None, "FFmpeg Missing",
            "FFmpeg could not be installed.\nPlease install it manually."
        )
        return

    dlg = SimpleFFmpegDialog(ff)
    dlg.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()