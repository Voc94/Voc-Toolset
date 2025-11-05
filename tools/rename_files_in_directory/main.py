# FILE RENAMING ON EXTENSION AND WITH RENAMING SETTINGS FOR COUNT/ALPHABET
from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Iterator, List, Tuple

from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QGridLayout, QLabel, QLineEdit,
    QPushButton, QComboBox, QCheckBox, QTextEdit, QWidget, QMessageBox
)
from PySide6.QtCore import Qt


# ---------------------------- Core logic ------------------------------------

@dataclass(frozen=True)
class Options:
    root: Path
    mode: str               # "numbers" | "letters"
    start: str              # numbers: int as str; letters: single char
    end: str                # numbers: int as str; letters: single char
    uppercase: bool         # letters only
    exts: List[str]         # ["png","jpg"]
    recursive: bool
    first_per_dir: bool
    zero_pad: int           # for numbers
    dry_run: bool = False


def _normalize_exts(exts: Iterable[str]) -> List[str]:
    out = []
    for e in exts:
        e = e.strip().lstrip(".").lower()
        if e:
            out.append(e)
    return out or ["png", "jpg", "jpeg"]


def _iter_files(root: Path, exts: List[str], recursive: bool, first_per_dir: bool) -> Iterator[Path]:
    """
    Yield files matching extensions. If first_per_dir=True, yield at most one file per directory.
    """
    if not recursive:
        files = sorted([p for p in root.iterdir() if p.is_file() and p.suffix.lower().lstrip(".") in exts])
        if first_per_dir:
            # first by name
            if files:
                yield files[0]
        else:
            for f in files:
                yield f
        return

    # recursive
    for dirpath, dirnames, filenames in os.walk(root):
        dirpath = Path(dirpath)
        matches = [dirpath / f for f in filenames if f.lower().split(".")[-1] in exts]
        matches.sort()
        if first_per_dir:
            if matches:
                yield matches[0]
        else:
            for m in matches:
                yield m


def _sequence_letters(start: str, end: str, uppercase: bool) -> List[str]:
    if not (len(start) == len(end) == 1 and start.isalpha() and end.isalpha()):
        raise ValueError("For letters, start/end must be single alphabetic characters.")
    a, b = ord(start), ord(end)
    step = 1 if b >= a else -1
    seq = [chr(c) for c in range(a, b + step, step)]
    if uppercase:
        seq = [s.upper() for s in seq]
    else:
        seq = [s.lower() for s in seq]
    return seq


def _sequence_numbers(start: str, end: str, zero_pad: int) -> List[str]:
    try:
        s, e = int(start), int(end)
    except ValueError:
        raise ValueError("For numbers, start/end must be integers.")
    step = 1 if e >= s else -1
    width = max(zero_pad, len(str(max(abs(s), abs(e)))))
    return [f"{n:0{width}d}" for n in range(s, e + step, step)]


def _build_new_name(stem: str, ext: str) -> str:
    # final name = <stem><ext>
    return f"{stem}{ext}"


def plan_renames(opts: Options) -> Tuple[List[Tuple[Path, Path]], List[str]]:
    """
    Returns (moves, warnings)
    - moves: list of (src, dst)
    - warnings: problems encountered (collisions etc)
    """
    warnings: List[str] = []

    exts = _normalize_exts(opts.exts)
    files = list(_iter_files(opts.root, exts, opts.recursive, opts.first_per_dir))

    if opts.mode == "letters":
        seq = _sequence_letters(opts.start, opts.end, opts.uppercase)
    elif opts.mode == "numbers":
        seq = _sequence_numbers(opts.start, opts.end, opts.zero_pad)
    else:
        raise ValueError("mode must be 'letters' or 'numbers'.")

    # Plan pairing: if more files than seq -> stop at min
    files.sort()
    n = min(len(files), len(seq))
    if n == 0:
        return [], ["No files match the criteria."]

    moves: List[Tuple[Path, Path]] = []
    used_targets = set()

    for i in range(n):
        src = files[i]
        ext = src.suffix  # keep the original extension
        stem = seq[i]
        dst = src.with_name(_build_new_name(stem, ext))

        # Avoid collisions (existing file or duplicate target)
        if dst.exists() or dst in used_targets:
            # try suffixes -1..-999
            found = False
            for k in range(1, 1000):
                try_dst = src.with_name(_build_new_name(f"{stem}-{k}", ext))
                if not try_dst.exists() and try_dst not in used_targets:
                    dst = try_dst
                    found = True
                    break
            if not found:
                warnings.append(f"Skip (collision): {src.name} -> {stem}{ext}")
                continue

        moves.append((src, dst))
        used_targets.add(dst)

    return moves, warnings


def execute_renames(moves: List[Tuple[Path, Path]], dry_run: bool) -> Tuple[int, List[str]]:
    """
    Apply planned renames. Returns (applied_count, errors)
    """
    errors: List[str] = []
    applied = 0
    for src, dst in moves:
        if dry_run:
            continue
        try:
            os.replace(src, dst)  # atomic on same filesystem
            applied += 1
        except Exception as e:
            errors.append(f"Failed: {src.name} -> {dst.name} ({e})")
    return applied, errors


# ---------------------------- GUI -------------------------------------------

class RenameDialog(QDialog):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Rename Files")
        self.setModal(True)
        self.setMinimumWidth(560)

        g = QGridLayout(self)
        row = 0

        # Directory row
        g.addWidget(QLabel("Directory:"), row, 0)
        self.dir_edit = QLineEdit()
        self.dir_btn = QPushButton("Browse…")
        self.dir_btn.clicked.connect(self._pick_dir)
        g.addWidget(self.dir_edit, row, 1)
        g.addWidget(self.dir_btn, row, 2)
        row += 1

        # Mode row
        g.addWidget(QLabel("Mode:"), row, 0)
        self.mode = QComboBox()
        self.mode.addItems(["numbers", "letters"])
        g.addWidget(self.mode, row, 1, 1, 2)
        row += 1

        # Range row (start/end)
        g.addWidget(QLabel("Start:"), row, 0)
        self.start_edit = QLineEdit()
        g.addWidget(self.start_edit, row, 1)
        g.addWidget(QLabel("End:"), row, 2)
        self.end_edit = QLineEdit()
        g.addWidget(self.end_edit, row, 3)
        row += 1

        # Letter case + zero pad
        g.addWidget(QLabel("Uppercase (letters):"), row, 0)
        self.uppercase = QCheckBox()
        g.addWidget(self.uppercase, row, 1)

        g.addWidget(QLabel("Zero pad (numbers):"), row, 2)
        self.zero_pad = QLineEdit()
        self.zero_pad.setPlaceholderText("e.g. 2 for 01..09")
        g.addWidget(self.zero_pad, row, 3)
        row += 1

        # Extensions
        g.addWidget(QLabel("Extensions:"), row, 0)
        self.exts = QLineEdit()
        self.exts.setPlaceholderText("png,jpg,jpeg")
        g.addWidget(self.exts, row, 1, 1, 3)
        row += 1

        # Flags
        self.recursive = QCheckBox("Recurse into subdirectories")
        self.first_per_dir = QCheckBox("Only first match per directory")
        g.addWidget(self.recursive, row, 0, 1, 2)
        g.addWidget(self.first_per_dir, row, 2, 1, 2)
        row += 1

        # Buttons
        self.preview_btn = QPushButton("Preview")
        self.run_btn = QPushButton("Rename")
        self.preview_btn.clicked.connect(lambda: self._run(dry=True))
        self.run_btn.clicked.connect(lambda: self._run(dry=False))
        g.addWidget(self.preview_btn, row, 2)
        g.addWidget(self.run_btn, row, 3)
        row += 1

        # Log/preview pane
        self.out = QTextEdit()
        self.out.setReadOnly(True)
        g.addWidget(self.out, row, 0, 1, 4)
        row += 1

        # Sensible defaults
        self.mode.setCurrentText("numbers")
        self.start_edit.setText("1")
        self.end_edit.setText("99")
        self.zero_pad.setText("2")
        self.exts.setText("png,jpg,jpeg")

    def _pick_dir(self):
        path = QFileDialog.getExistingDirectory(self, "Select a directory", "")
        if path:
            self.dir_edit.setText(path)

    def _opts(self, dry: bool) -> Options | None:
        root_str = self.dir_edit.text().strip()
        if not root_str:
            QMessageBox.warning(self, "Missing", "Please choose a directory.")
            return None
        root = Path(root_str)
        if not root.exists():
            QMessageBox.critical(self, "Invalid", "Directory does not exist.")
            return None

        mode = self.mode.currentText()
        start = self.start_edit.text().strip()
        end = self.end_edit.text().strip()
        uppercase = self.uppercase.isChecked()
        exts = _normalize_exts(self.exts.text().split(","))
        recursive = self.recursive.isChecked()
        first = self.first_per_dir.isChecked()
        pad = 0
        if mode == "numbers":
            z = self.zero_pad.text().strip()
            if z:
                try:
                    pad = max(0, int(z))
                except ValueError:
                    QMessageBox.warning(self, "Invalid", "Zero pad must be an integer.")
                    return None

        return Options(
            root=root,
            mode=mode,
            start=start,
            end=end,
            uppercase=uppercase,
            exts=exts,
            recursive=recursive,
            first_per_dir=first,
            zero_pad=pad,
            dry_run=dry,
        )

    def _run(self, dry: bool):
        self.out.clear()
        opts = self._opts(dry)
        if not opts:
            return
        try:
            moves, warnings = plan_renames(opts)
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            return

        if not moves and warnings:
            self.out.append("\n".join(f"⚠️  {w}" for w in warnings))
            return

        if dry:
            self.out.append("PREVIEW:")
            for s, d in moves:
                self.out.append(f"{s.name}  →  {d.name}")
            if warnings:
                self.out.append("\nWarnings:")
                for w in warnings:
                    self.out.append(f"⚠️  {w}")
            return

        applied, errors = execute_renames(moves, dry_run=False)
        self.out.append(f"Applied {applied}/{len(moves)} rename(s).")
        if warnings:
            self.out.append("\nWarnings:")
            for w in warnings:
                self.out.append(f"⚠️  {w}")
        if errors:
            self.out.append("\nErrors:")
            for e in errors:
                self.out.append(f"❌  {e}")


# ---------------------------- CLI -------------------------------------------

def parse_args(argv: List[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Rename files in a directory by number/letter sequences.")
    p.add_argument("root", nargs="?", help="Target directory. If omitted, GUI is shown.")
    p.add_argument("--mode", choices=["numbers", "letters"], default="numbers")
    p.add_argument("--start", default="1", help="Start of range (int or letter)")
    p.add_argument("--end", default="99", help="End of range (int or letter)")
    p.add_argument("--uppercase", action="store_true", help="Uppercase letters (letters mode)")
    p.add_argument("--exts", default="png,jpg,jpeg", help="Extensions, comma separated")
    p.add_argument("--recursive", action="store_true", help="Recurse into subdirectories")
    p.add_argument("--first-per-dir", action="store_true", help="Rename only first match per directory")
    p.add_argument("--zero-pad", type=int, default=2, help="Zero padding width for numbers")
    p.add_argument("--dry-run", action="store_true", help="Preview without applying changes")
    return p.parse_args(argv)


def run_cli(ns: argparse.Namespace) -> int:
    root = Path(ns.root)
    opts = Options(
        root=root,
        mode=ns.mode,
        start=str(ns.start),
        end=str(ns.end),
        uppercase=bool(ns.uppercase),
        exts=_normalize_exts(ns.exts.split(",")),
        recursive=bool(ns.recursive),
        first_per_dir=bool(ns.first_per_dir),
        zero_pad=int(ns.zero_pad),
        dry_run=bool(ns.dry_run),
    )
    moves, warnings = plan_renames(opts)
    if opts.dry_run:
        print("PREVIEW:")
        for s, d in moves:
            print(f"{s}  ->  {d}")
        for w in warnings:
            print(f"WARNING: {w}")
        return 0

    applied, errors = execute_renames(moves, dry_run=False)
    print(f"Applied {applied}/{len(moves)} rename(s).")
    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}")
    return 0 if not errors else 2


# ---------------------------- Entrypoint ------------------------------------

def main():
    import sys
    # If arguments include a root folder, run headless CLI.
    ns = parse_args(sys.argv[1:])
    if ns.root:
        raise SystemExit(run_cli(ns))

    # Otherwise launch a tiny Qt GUI
    app = QApplication(sys.argv)
    dlg = RenameDialog()
    dlg.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
