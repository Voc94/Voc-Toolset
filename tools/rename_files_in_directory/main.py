from PySide6.QtWidgets import QFileDialog

folder = QFileDialog.getExistingDirectory(
    None,
    "Select a directory",
    "",
)

print("Selected:", folder)
