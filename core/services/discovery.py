# core/discovery.py
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from core.model.ScriptEntry import ScriptEntry

META_FILES = ("script.json", "tool.json")

def discover_scripts(scripts_dir: Path) -> List[ScriptEntry]:
    entries: List[ScriptEntry] = []

    print(f"[discovery] scripts_dir arg: {scripts_dir}")
    print(f"[discovery] scripts_dir absolute: {scripts_dir.resolve()}")
    if not scripts_dir.exists():
        print("[discovery] scripts_dir DOES NOT EXIST")
        return entries

    for child in sorted(scripts_dir.iterdir()):
        print(f"[discovery] checking: {child}  (is_dir={child.is_dir()})")
        if not child.is_dir():
            continue

        main_py = child / "main.py"
        print(f"[discovery]   main.py path: {main_py.resolve()}  exists={main_py.exists()}")
        if not main_py.exists():
            continue

        # defaults
        script_id = child.name
        name = script_id.replace("_", " ").title()
        args: list[str] = []
        icon_path: Optional[Path] = None
        env: Optional[dict[str, str]] = None

        # metadata (optional)
        meta_path = next((child / m for m in META_FILES if (child / m).exists()), None)
        if meta_path:
            print(f"[discovery]   metadata: {meta_path.resolve()}")
            try:
                data = json.loads(meta_path.read_text(encoding="utf-8"))
                name = data.get("name", name)
                if isinstance(data.get("args"), list):
                    args = [str(a) for a in data["args"]]
                icon = data.get("icon")
                if icon:
                    p = (child / icon).resolve()
                    if p.exists():
                        icon_path = p
                env_raw = data.get("env")
                if isinstance(env_raw, dict):
                    env = {str(k): str(v) for k, v in env_raw.items()}
            except Exception as e:
                print(f"[discovery]   metadata error: {e!r}")

        entries.append(
            ScriptEntry(
                id=script_id,
                name=name,
                path=main_py.resolve(),
                args=tuple(args),
                icon=icon_path,
                working_dir=child.resolve(),
                env=env,
            )
        )

    print(f"[discovery] total discovered: {len(entries)}")
    return entries
