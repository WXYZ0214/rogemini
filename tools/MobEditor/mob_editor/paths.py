# -*- coding: utf-8 -*-
"""伺服器根目錄偵測。"""

from __future__ import annotations

import sys
from pathlib import Path


def _looks_like_server_root(path: Path) -> bool:
    return (path / "db").is_dir() and (
        (path / "db" / "pre-re" / "mob_db.yml").is_file()
        or (path / "db" / "mob_db.yml").is_file()
    )


def find_server_root(explicit: str | None = None) -> Path | None:
    if explicit:
        p = Path(explicit).resolve()
        if _looks_like_server_root(p):
            return p

    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent)
    else:
        here = Path(__file__).resolve()
        # tools/MobEditor/mob_editor → tools/MobEditor → tools → server root
        candidates.extend([here.parent, here.parent.parent, here.parent.parent.parent])

    cwd = Path.cwd().resolve()
    candidates.extend([cwd, cwd.parent])

    for c in candidates:
        if _looks_like_server_root(c):
            return c
        # exe 放在 tools/MobEditor/dist 時往上找
        for up in c.parents:
            if _looks_like_server_root(up):
                return up
    return None
