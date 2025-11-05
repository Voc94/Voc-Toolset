# WORD VARIABLE RENAMING
from __future__ import annotations

import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set, Iterable, Tuple, Optional

from docx import Document
from docx.oxml.text.paragraph import CT_P
from docx.oxml.table import CT_Tbl
from docx.text.paragraph import Paragraph
from docx.table import _Cell, Table
from docx.shared import Pt
from docx.enum.text import WD_UNDERLINE

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QGridLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QWidget, QHBoxLayout, QVBoxLayout, QComboBox, QSpinBox, QCheckBox,
    QMessageBox, QLayout
)

# -------------------------- placeholders & fonts -----------------------------

PLACEHOLDER_RE = re.compile(r"\{\{\s*([A-Za-z0-9_]+)\s*\}\}")

HANDWRITING_FONTS = [
    "Segoe Script", "Bradley Hand", "Brush Script MT", "Comic Sans MS",
    "Lucida Handwriting", "Snell Roundhand", "Noteworthy"
]
DEFAULT_FONT = "Calibri"


@dataclass
class FieldStyle:
    font: str = DEFAULT_FONT
    size_pt: int = 12
    bold: bool = False
    italic: bool = False
    underline: bool = False
    handwriting: bool = False


@dataclass
class FieldEntry:
    key: str
    value: str = ""
    style: FieldStyle = field(default_factory=FieldStyle)


# -------------------------- DOCX helpers ------------------------------------

def iter_paragraphs_tables(doc: Document) -> Iterable[Tuple[str, object]]:
    """Yield ('p', Paragraph) and ('tbl', Table) in document order."""
    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            yield "p", Paragraph(child, doc)
        elif isinstance(child, CT_Tbl):
            yield "tbl", Table(child, doc)


def extract_placeholders(path: Path) -> List[str]:
    """
    Find {{placeholders}} in paragraphs and tables, preserving the
    order they first appear in the document (no alphabetical sort).
    De-duplicates by first occurrence.
    """
    doc = Document(str(path))
    seen: set[str] = set()
    ordered: list[str] = []

    for kind, node in iter_paragraphs_tables(doc):
        if kind == "p":
            text = node.text or ""
            for m in PLACEHOLDER_RE.finditer(text):
                key = m.group(1)
                if key not in seen:
                    seen.add(key)
                    ordered.append(key)
        else:
            tbl: Table = node
            for row in tbl.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        text = p.text or ""
                        for m in PLACEHOLDER_RE.finditer(text):
                            key = m.group(1)
                            if key not in seen:
                                seen.add(key)
                                ordered.append(key)

    return ordered


def _apply_style_to_run(run, style: FieldStyle):
    run.font.name = HANDWRITING_FONTS[0] if style.handwriting else (style.font or DEFAULT_FONT)
    run.font.size = Pt(max(1, int(style.size_pt)))
    run.bold = bool(style.bold)
    run.italic = bool(style.italic)
    run.underline = WD_UNDERLINE.SINGLE if style.underline else None


def _replace_in_paragraph(par: Paragraph, mapping: Dict[str, FieldEntry]):
    text = par.text
    if not text or "{{" not in text:
        return

    # 1) Build ordered segments (literal text or key reference)
    parts: List[Tuple[str, Optional[str]]] = []
    idx = 0
    for m in PLACEHOLDER_RE.finditer(text):
        if m.start() > idx:
            parts.append((text[idx:m.start()], None))
        parts.append(("", m.group(1)))
        idx = m.end()
    if idx < len(text):
        parts.append((text[idx:], None))

    # 2) Clear ALL runs at once (correct approach)
    p_elm = par._element
    for r in list(par.runs):
        r._element.getparent().remove(r._element)

    # 3) Re-insert runs *in original order*
    for literal, key in parts:
        if key is None:
            if literal:
                par.add_run(literal)
        else:
            entry = mapping.get(key)
            if not entry:
                par.add_run(f"{{{{{key}}}}}")
            else:
                run = par.add_run(entry.value)
                _apply_style_to_run(run, entry.style)


def _replace_in_cell(cell: _Cell, mapping: Dict[str, FieldEntry]):
    for p in list(cell.paragraphs):
        _replace_in_paragraph(p, mapping)


def fill_placeholders(template_path: Path, out_docx_path: Path, fields: List[FieldEntry]):
    doc = Document(str(template_path))
    mapping: Dict[str, FieldEntry] = {f.key: f for f in fields}

    for kind, node in iter_paragraphs_tables(doc):
        if kind == "p":
            _replace_in_paragraph(node, mapping)
        else:
            tbl: Table = node
            for row in tbl.rows:
                for cell in row.cells:
                    _replace_in_cell(cell, mapping)

    doc.save(str(out_docx_path))


# -------------------------- PDF export --------------------------------------

def export_pdf_from_docx(docx_path: Path, pdf_path: Path) -> None:
    """
    Try docx2pdf (needs MS Word on Win/macOS), else LibreOffice 'soffice'.
    Raises RuntimeError on failure.
    """
    # 1) docx2pdf
    try:
        from docx2pdf import convert as docx2pdf_convert  # type: ignore
        docx2pdf_convert(str(docx_path), str(pdf_path))
        if not pdf_path.exists():
            raise RuntimeError("docx2pdf did not produce a PDF.")
        return
    except Exception as e:
        last_err = e

    # 2) LibreOffice fallback
    soffice = shutil.which("soffice") or shutil.which("soffice.exe")
    if soffice:
        outdir = str(pdf_path.parent)
        cmd = [soffice, "--headless", "--convert-to", "pdf", "--outdir", outdir, str(docx_path)]
        try:
            subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            produced = docx_path.with_suffix(".pdf")
            if produced.exists():
                if produced.resolve() != pdf_path.resolve():
                    produced.replace(pdf_path)
                return
        except Exception as e:
            last_err = e

    raise RuntimeError(
        "Unable to export PDF. Install 'docx2pdf' (with MS Word), "
        "or install LibreOffice ('soffice' in PATH). "
        f"Last error: {last_err}"
    )


# -------------------------- GUI ---------------------------------------------

class FieldRow(QWidget):
    """Row for one placeholder: value + style controls."""
    def __init__(self, key: str, parent=None):
        super().__init__(parent)
        self.key = key

        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)

        self.value = QLineEdit(); self.value.setPlaceholderText(key)
        self.bold = QCheckBox("B"); self.bold.setToolTip("Bold")
        self.italic = QCheckBox("I"); self.italic.setToolTip("Italic")
        self.underline = QCheckBox("U"); self.underline.setToolTip("Underline")
        self.hand = QCheckBox("Handwriting")

        self.font = QComboBox(); self.font.setEditable(True)
        base_fonts = [DEFAULT_FONT, "Arial", "Times New Roman", "Verdana", "Tahoma"] + HANDWRITING_FONTS
        for f in dict.fromkeys(base_fonts):
            self.font.addItem(f)

        self.size = QSpinBox(); self.size.setRange(6, 96); self.size.setValue(12)

        lay.addWidget(QLabel(f"{{{{{key}}}}}"))
        lay.addWidget(self.value, 1)
        lay.addWidget(self.bold)
        lay.addWidget(self.italic)
        lay.addWidget(self.underline)
        lay.addWidget(self.hand)
        lay.addWidget(QLabel("Font")); lay.addWidget(self.font)
        lay.addWidget(QLabel("Size")); lay.addWidget(self.size)

    def to_entry(self) -> FieldEntry:
        style = FieldStyle(
            font=self.font.currentText().strip() or DEFAULT_FONT,
            size_pt=self.size.value(),
            bold=self.bold.isChecked(),
            italic=self.italic.isChecked(),
            underline=self.underline.isChecked(),
            handwriting=self.hand.isChecked(),
        )
        return FieldEntry(key=self.key, value=self.value.text(), style=style)


class AnnotateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Word Doc Annotation Writer")
        self.setMinimumSize(780, 560)

        main = QVBoxLayout(self)
        main.setContentsMargins(10, 10, 10, 10)
        main.setSpacing(10)

        # Template + output controls
        g = QGridLayout()
        g.setHorizontalSpacing(8)

        self.tpl_edit = QLineEdit()
        self.tpl_btn = QPushButton("Choose template…")
        self.tpl_btn.clicked.connect(self._pick_template)

        self.use_template_name = QCheckBox("Use template name")
        self.use_template_name.setChecked(True)

        self.format = QComboBox()
        self.format.addItems(["PDF", "DOCX"])

        self.out_edit = QLineEdit()
        self.out_btn = QPushButton("Choose output…")
        self.out_btn.clicked.connect(self._pick_output)

        # initial enable/disable + connections
        self._toggle_output_enabled()
        self.use_template_name.toggled.connect(self._toggle_output_enabled)
        self.format.currentTextChanged.connect(self._maybe_update_auto_path)

        g.addWidget(QLabel("Template (.docx):"), 0, 0)
        g.addWidget(self.tpl_edit, 0, 1)
        g.addWidget(self.tpl_btn, 0, 2)

        g.addWidget(QLabel("Output format:"), 1, 0)
        g.addWidget(self.format, 1, 1)
        g.addWidget(self.use_template_name, 1, 2)

        g.addWidget(QLabel("Output path:"), 2, 0)
        g.addWidget(self.out_edit, 2, 1)
        g.addWidget(self.out_btn, 2, 2)

        main.addLayout(g)

        # Placeholder form (scrollable)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.form_host = QWidget()
        self.form_v = QVBoxLayout(self.form_host)
        self.form_v.setContentsMargins(0, 0, 0, 0)
        self.form_v.setSpacing(6)
        self.scroll.setWidget(self.form_host)
        main.addWidget(self.scroll, 1)

        # Actions
        row = QHBoxLayout()
        self.scan_btn = QPushButton("Scan placeholders")
        self.scan_btn.clicked.connect(self._scan)
        self.run_btn = QPushButton("Generate")
        self.run_btn.clicked.connect(self._generate)
        row.addStretch(1)
        row.addWidget(self.scan_btn)
        row.addWidget(self.run_btn)
        main.addLayout(row)

        self._rows: List[FieldRow] = []

    # ---------------- helpers / UI ----------------

    def _toggle_output_enabled(self):
        """Enable/disable output path controls when 'Use template name' is checked."""
        auto = self.use_template_name.isChecked()
        self.out_edit.setEnabled(not auto)
        self.out_btn.setEnabled(not auto)
        if auto:
            self._maybe_update_auto_path()

    def _maybe_update_auto_path(self):
        """If auto mode is on and template is set, fill output path = template name + chosen suffix."""
        if not self.use_template_name.isChecked():
            return
        tpl_text = self.tpl_edit.text().strip()
        if not tpl_text:
            return
        tpl = Path(tpl_text)
        suffix = ".pdf" if self.format.currentText() == "PDF" else ".docx"
        self.out_edit.setText(str(tpl.with_suffix(suffix)))

    def _pick_template(self):
        p = QFileDialog.getOpenFileName(self, "Select template", "", "Word Document (*.docx)")[0]
        if p:
            self.tpl_edit.setText(p)
            self._maybe_update_auto_path()

    def _pick_output(self):
        if self.format.currentText() == "PDF":
            p = QFileDialog.getSaveFileName(self, "Select output PDF", "", "PDF (*.pdf)")[0]
            if p and not p.lower().endswith(".pdf"):
                p += ".pdf"
        else:
            p = QFileDialog.getSaveFileName(self, "Select output DOCX", "", "Word Document (*.docx)")[0]
            if p and not p.lower().endswith(".docx"):
                p += ".docx"
        if p:
            self.out_edit.setText(p)

    def _clear_form(self):
        """Remove ALL items (widgets, nested layouts, spacers) from the form layout."""

        def _clear_layout(lay: QLayout):
            while lay.count():
                item = lay.takeAt(0)
                w = item.widget()
                child_lay = item.layout()
                if w is not None:
                    w.setParent(None)
                    w.deleteLater()
                elif child_lay is not None:
                    _clear_layout(child_lay)
                # spacer items are just dropped here and GC'd

        _clear_layout(self.form_v)
        self._rows.clear()

    def _scan(self):
        path = self.tpl_edit.text().strip()
        if not path:
            QMessageBox.warning(self, "Missing template", "Please choose a .docx template.")
            return
        tpl = Path(path)
        if not tpl.exists():
            QMessageBox.critical(self, "Not found", "Template file does not exist.")
            return

        try:
            keys = extract_placeholders(tpl)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to read template: {e}")
            return

        self._clear_form()
        if not keys:
            self.form_v.addWidget(QLabel("No placeholders found (use {{name}} format)."))
            return

        for k in keys:
            row = FieldRow(k)
            self._rows.append(row)
            self.form_v.addWidget(row)

        self.form_v.addStretch(1)

    def _collect_fields(self) -> List[FieldEntry]:
        return [r.to_entry() for r in self._rows]

    def _generate(self):
        tpl = Path(self.tpl_edit.text().strip()) if self.tpl_edit.text().strip() else None
        if not tpl or not tpl.exists():
            QMessageBox.warning(self, "Missing", "Valid template required.")
            return

        fmt = self.format.currentText()
        # Decide destination path
        out_text = self.out_edit.text().strip()
        if self.use_template_name.isChecked() or not out_text:
            out_path = tpl.with_suffix(".pdf" if fmt == "PDF" else ".docx")
        else:
            out_path = Path(out_text)

        # Always create DOCX first
        docx_out = out_path if fmt == "DOCX" else tpl.with_name(tpl.stem + "_filled.docx")

        fields = self._collect_fields()
        try:
            fill_placeholders(tpl, docx_out, fields)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to generate DOCX:\n{e}")
            return

        if fmt == "DOCX":
            QMessageBox.information(self, "Done", f"Created:\n{docx_out}")
            return

        # Convert to PDF
        pdf_out = out_path.with_suffix(".pdf")
        try:
            export_pdf_from_docx(docx_out, pdf_out)
        except Exception as e:
            QMessageBox.critical(
                self, "PDF export failed",
                f"{e}\n\nA DOCX was still created here:\n{docx_out}"
            )
            return

        QMessageBox.information(self, "Done", f"Created:\n{pdf_out}")


# -------------------------- entrypoint --------------------------------------

def main():
    import sys
    app = QApplication(sys.argv)
    dlg = AnnotateDialog()
    dlg.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
