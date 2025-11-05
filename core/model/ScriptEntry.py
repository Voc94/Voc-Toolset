# core/model/ScriptEntry.py
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Sequence, Optional

@dataclass
class ScriptEntry:
    id: str
    name: str
    path: Path
    args: Sequence[str] = field(default_factory=list)
    icon: Optional[Path] = None
    env: Optional[Mapping[str, str]] = None
    working_dir: Optional[Path] = None   # ← add this
