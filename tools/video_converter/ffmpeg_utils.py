#!/usr/bin/env python3
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Optional

# --- Paths & URLs ------------------------------------------------------------

IS_WINDOWS = (os.name == "nt")

# Where we place a local install if needed
LOCAL_INSTALL_DIR = Path(r"C:\ffmpeg") if IS_WINDOWS else Path.home() / ".local" / "ffmpeg"
LOCAL_BIN = LOCAL_INSTALL_DIR / "bin"
LOCAL_EXE = LOCAL_BIN / ("ffmpeg.exe" if IS_WINDOWS else "ffmpeg")

# Official static builds (Windows)
GYAN_ZIP_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"

# --- Helpers ----------------------------------------------------------------

def _creationflags_no_window() -> int:
    # CREATE_NO_WINDOW = 0x08000000 on Windows; no-op elsewhere
    return 0x08000000 if IS_WINDOWS else 0

def _run_quiet(cmd: list[str]) -> subprocess.CompletedProcess:
    """Run a command with no visible window and no console spam."""
    return subprocess.run(
        cmd,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        creationflags=_creationflags_no_window()
    )

# --- Discovery ---------------------------------------------------------------

def find_ffmpeg() -> Optional[str]:
    """Return an ffmpeg executable path if discoverable, else None."""
    # 0) previously self-installed local copy
    if LOCAL_EXE.exists():
        return str(LOCAL_EXE)

    # 1) PATH
    for name in ("ffmpeg", "ffmpeg.exe"):
        p = shutil.which(name)
        if p:
            return p

    # 2) common Windows locations
    if IS_WINDOWS:
        common = [
            r"C:\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files\ffmpeg\bin\ffmpeg.exe",
            r"C:\Program Files (x86)\ffmpeg\bin\ffmpeg.exe",
        ]
        for w in common:
            if Path(w).exists():
                return w

    return None

# --- Installers (non-interactive) -------------------------------------------

def _install_via_zip_windows() -> Optional[str]:
    """
    Download and unpack a static build to LOCAL_INSTALL_DIR.
    Fully silent; no prompts. Windows-only here.
    """
    try:
        LOCAL_BIN.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmpd:
            tmp = Path(tmpd)
            zip_path = tmp / "ffmpeg.zip"

            # Download quietly
            with urllib.request.urlopen(GYAN_ZIP_URL) as r, open(zip_path, "wb") as f:
                f.write(r.read())

            # Extract
            with zipfile.ZipFile(zip_path, "r") as z:
                z.extractall(tmp)

            # Find the extracted "ffmpeg-*" folder and copy into install dir
            extracted_root = next(tmp.glob("ffmpeg-*"))
            shutil.copytree(extracted_root, LOCAL_INSTALL_DIR, dirs_exist_ok=True)

        exe = LOCAL_EXE
        if exe.exists():
            return str(exe)
    except Exception:
        return None
    return None


def _install_via_winget() -> Optional[str]:
    wg = shutil.which("winget")
    if not wg:
        return None
    try:
        # Non-interactive: accept both source & package agreements, silent install
        _run_quiet([wg, "install", "--id", "Gyan.FFmpeg", "-e",
                    "--silent", "--accept-package-agreements", "--accept-source-agreements"])
        return find_ffmpeg()
    except Exception:
        return None


def _install_via_choco() -> Optional[str]:
    ch = shutil.which("choco")
    if not ch:
        return None
    try:
        # Non-interactive: -y and no progress
        _run_quiet([ch, "install", "ffmpeg", "-y", "--no-progress"])
        return find_ffmpeg()
    except Exception:
        return None

# --- Public API --------------------------------------------------------------

def auto_install_ffmpeg() -> Optional[str]:
    """
    Try to auto-install ffmpeg. Returns the ffmpeg path on success, else None.
    Order:
      1) Silent ZIP (Windows)  <-- avoids winget prompts entirely
      2) winget (with accept flags)
      3) choco (with -y)
    On non-Windows, return None (let user manage via package manager).
    """
    # If it's already present, we're done
    if (p := find_ffmpeg()):
        return p

    if IS_WINDOWS:
        # Prefer silent ZIP to avoid any interactive prompts
        if (p := _install_via_zip_windows()):
            return p
        if (p := _install_via_winget()):
            return p
        if (p := _install_via_choco()):
            return p

    return None


def ensure_ffmpeg() -> Optional[str]:
    """Return a usable ffmpeg path, attempting installation if necessary."""
    return find_ffmpeg() or auto_install_ffmpeg()
