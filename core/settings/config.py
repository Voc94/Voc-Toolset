# core/settings/config.py
from dataclasses import dataclass
from pathlib import Path

_DEFAULT_ICON = Path(__file__).resolve().parent.parent / "VOC.png"

@dataclass(frozen=True)
class Config:
    app_name: str = "Voc ToolSet"   # ← ToolSet
    window_width: int = 920
    window_height: int = 620
    font_size: int = 14
    theme: str = "dark"
    icon_path: Path = _DEFAULT_ICON
