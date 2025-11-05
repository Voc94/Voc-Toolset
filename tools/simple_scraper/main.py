#!/usr/bin/env python3
from __future__ import annotations

import sys
import csv
from urllib.parse import urljoin, urlparse
from dataclasses import dataclass
from typing import List, Optional

import requests
from bs4 import BeautifulSoup

from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QApplication, QDialog, QGridLayout, QLabel, QLineEdit, QPushButton,
    QTextEdit, QFileDialog, QHBoxLayout, QMessageBox, QComboBox
)

# ---------------- Data ----------------

@dataclass
class LinkItem:
    text: str
    url: str

@dataclass
class HeadlineItem:
    tag: str
    text: str

@dataclass
class ScrapeResult:
    base_url: str
    title: str
    headlines: List[HeadlineItem]
    links: List[LinkItem]
    selector_matches: List[str]  # display lines; include "text -> url" for anchors
    selector_used: bool          # True if a selector was provided
    selector_str: str            # The selector string used (for display/debug)


# ---------------- Worker (runs in background thread) ----------------

class ScrapeWorker(QThread):
    done = Signal(ScrapeResult)
    failed = Signal(str)

    def __init__(self, url: str, selector: str, parent=None):
        super().__init__(parent)
        self.url = url.strip()
        self.selector = (selector or "").strip()

    def run(self):
        try:
            parsed = urlparse(self.url)
            if not parsed.scheme or not parsed.netloc:
                raise ValueError("Please provide a valid absolute URL, e.g. https://example.com")

            # ✅ Modern browser-like headers
            headers = {
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/123.0 Safari/537.36"
                ),
                "Accept": (
                    "text/html,application/xhtml+xml,application/xml;"
                    "q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
                ),
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": self.url,
                "Connection": "keep-alive",
                "Sec-Fetch-Dest": "document",
                "Sec-Fetch-Mode": "navigate",
                "Sec-Fetch-Site": "same-origin",
                "Upgrade-Insecure-Requests": "1",
            }

            resp = requests.get(
                self.url,
                headers=headers,
                timeout=20,
                allow_redirects=True
            )

            # Basic bot/JS challenge detection (best-effort)
            if "To continue, please enable JavaScript" in resp.text:
                raise RuntimeError("Page requires JavaScript (JS challenge).")

            if resp.status_code >= 400:
                raise RuntimeError(f"HTTP error {resp.status_code}")

            soup = BeautifulSoup(resp.text, "html.parser")

            title = (soup.title.get_text(strip=True) if soup.title else "") or "(no <title>)"

            headlines: List[HeadlineItem] = []
            links: List[LinkItem] = []
            selector_matches: List[str] = []

            if self.selector:
                # 🔎 Selector mode: only output matches; also collect links if matches are anchors
                try:
                    for el in soup.select(self.selector):
                        text = el.get_text(" ", strip=True)
                        if hasattr(el, "get"):
                            href = el.get("href", "").strip() if el.name == "a" or el.has_attr("href") else ""
                        else:
                            href = ""
                        display_line: str
                        if href:
                            abs_url = urljoin(resp.url, href)
                            links.append(LinkItem(text=text or "(no text)", url=abs_url))
                            display_line = f"{text or '(no text)'} -> {abs_url}"
                        else:
                            display_line = text or "(no text)"
                        selector_matches.append(display_line)
                except Exception as e:
                    selector_matches = [f"(Invalid CSS selector: {e})"]

                # In selector mode, we intentionally leave headlines empty and DO NOT collect all links
                self.done.emit(ScrapeResult(
                    base_url=resp.url,
                    title=title,
                    headlines=[],
                    links=links,  # only links that matched the selector (anchors)
                    selector_matches=selector_matches,
                    selector_used=True,
                    selector_str=self.selector
                ))
                return

            # 🧭 No selector provided: collect general page info
            for tag in ("h1", "h2", "h3"):
                for h in soup.select(tag):
                    txt = h.get_text(" ", strip=True)
                    if txt:
                        headlines.append(HeadlineItem(tag=tag, text=txt))

            for a in soup.select("a[href]"):
                href = a.get("href", "").strip()
                if not href:
                    continue
                abs_url = urljoin(resp.url, href)
                if abs_url.startswith(("javascript:", "mailto:")):
                    continue
                txt = a.get_text(" ", strip=True)
                links.append(LinkItem(text=txt, url=abs_url))

            self.done.emit(ScrapeResult(
                base_url=resp.url,
                title=title,
                headlines=headlines,
                links=links,
                selector_matches=[],  # none in non-selector mode
                selector_used=False,
                selector_str=""
            ))

        except Exception as e:
            self.failed.emit(str(e))


# ---------------- UI ----------------

class SimpleScraperDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Simple Web Scraper")
        self.setMinimumSize(800, 560)

        g = QGridLayout(self)
        r = 0

        # URL input
        g.addWidget(QLabel("URL:"), r, 0)
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("https://example.com")
        g.addWidget(self.url_edit, r, 1, 1, 3)
        r += 1

        # Optional CSS selector
        g.addWidget(QLabel("CSS selector (optional):"), r, 0)
        self.sel_edit = QLineEdit()
        self.sel_edit.setPlaceholderText("e.g. article h2 a, .post-title a")
        g.addWidget(self.sel_edit, r, 1, 1, 3)
        r += 1

        # Presets
        g.addWidget(QLabel("Preset:"), r, 0)
        self.preset = QComboBox()
        self.preset.addItems([
            "(none)",
            "a[href]",
            "h1, h2, h3",
            "article h2 a",
            ".post-title a",
            "main a",
        ])
        self.preset.currentTextChanged.connect(self._apply_preset)
        g.addWidget(self.preset, r, 1)
        r += 1

        # Buttons
        btn_row = QHBoxLayout()
        self.scrape_btn = QPushButton("Scrape")
        self.save_links_btn = QPushButton("Save Links CSV")
        self.save_links_btn.setEnabled(False)
        btn_row.addStretch(1)
        btn_row.addWidget(self.scrape_btn)
        btn_row.addWidget(self.save_links_btn)
        g.addLayout(btn_row, r, 0, 1, 4)
        r += 1

        # Output
        g.addWidget(QLabel("Output:"), r, 0, 1, 4)
        r += 1
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(360)
        g.addWidget(self.log, r, 0, 1, 4)
        r += 1

        # Wiring
        self.worker: Optional[ScrapeWorker] = None
        self.scrape_btn.clicked.connect(self._scrape)
        self.save_links_btn.clicked.connect(self._save_links)

        self._last_links: List[LinkItem] = []

    # ---- actions ----
    def _apply_preset(self, text: str):
        if text and text != "(none)":
            self.sel_edit.setText(text)
        else:
            self.sel_edit.clear()

    def _scrape(self):
        url = self.url_edit.text().strip()
        selector = self.sel_edit.text().strip()

        if not url:
            QMessageBox.warning(self, "Missing URL", "Please enter a URL to scrape.")
            return

        # Fresh output for each run to make differences obvious
        self.log.clear()

        self._append(f"🌐 Fetching: {url}\n")
        if selector:
            self._append(f"🔎 Selector: {selector}\n")

        self.scrape_btn.setEnabled(False)
        self.save_links_btn.setEnabled(False)
        self._last_links = []

        self.worker = ScrapeWorker(url, selector)
        self.worker.done.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_done(self, result: ScrapeResult):
        self._append("\n=== Page Title ===\n" + result.title + "\n")

        if result.selector_used:
            self._append("\n=== Selector Matches ===\n")
            if result.selector_matches:
                for i, line in enumerate(result.selector_matches, 1):
                    self._append(f"{i}. {line}\n")
            else:
                self._append("(no matches)\n")

            # Allow saving links ONLY for anchor matches
            self._last_links = result.links
            if self._last_links:
                self.save_links_btn.setEnabled(True)

            self._append("\n✔ Done (selector mode).\n")
            self.scrape_btn.setEnabled(True)
            return

        # Non-selector mode: show headlines and full link list
        if result.headlines:
            self._append("\n=== Headlines (h1–h3) ===\n")
            for h in result.headlines:
                self._append(f"[{h.tag}] {h.text}\n")

        self._append("\n=== Links ===\n")
        for i, li in enumerate(result.links[:300], 1):  # cap for UI snappiness
            txt = li.text or "(no text)"
            self._append(f"{i}. {txt} -> {li.url}\n")

        self._last_links = result.links
        if result.links:
            self.save_links_btn.setEnabled(True)

        self._append("\n✔ Done.\n")
        self.scrape_btn.setEnabled(True)

    def _on_failed(self, msg: str):
        self._append(f"\n❌ Error: {msg}\n")
        self.scrape_btn.setEnabled(True)
        self.save_links_btn.setEnabled(False)

    def _save_links(self):
        if not self._last_links:
            QMessageBox.information(self, "Nothing to save", "No links captured yet.")
            return

        path, _ = QFileDialog.getSaveFileName(self, "Save links CSV", "", "CSV (*.csv)")
        if not path:
            return

        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["text", "url"])
                for li in self._last_links:
                    w.writerow([li.text, li.url])
            self._append(f"\n💾 Saved {len(self._last_links)} links to: {path}\n")
        except Exception as e:
            QMessageBox.critical(self, "Save failed", str(e))

    def _append(self, text: str):
        # FIX: use class enum for the cursor position
        self.log.moveCursor(QTextCursor.End)
        self.log.insertPlainText(text)
        self.log.ensureCursorVisible()


# ---------------- Entry ----------------

def main():
    app = QApplication(sys.argv)
    dlg = SimpleScraperDialog()
    dlg.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
