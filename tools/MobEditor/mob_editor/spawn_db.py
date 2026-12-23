# -*- coding: utf-8 -*-
"""地圖生怪腳本解析／儲存（npc/pre-re/mobs、npc/custom/mobs）。"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

# map,x,y<tab>monster|boss_monster<tab>Name<tab>id,amount[,delay1[,delay2[,event]]]
_SPAWN_RE = re.compile(
    r"^"
    r"(?P<map>[^,]+),(?P<x>-?\d+),(?P<y>-?\d+)"
    r"\t"
    r"(?P<kind>monster|boss_monster)"
    r"\t"
    r"(?P<name>[^\t]+)"
    r"\t"
    r"(?P<rest>.+?)"
    r"\s*$"
)


def _detect_encoding(raw: bytes) -> str:
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    for enc in ("utf-8", "cp950", "big5"):
        try:
            raw.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return "utf-8"


@dataclass
class SpawnLine:
    file: str
    line_index: int  # 0-based
    map: str
    x: int
    y: int
    kind: str  # monster / boss_monster
    name: str
    mob_id: int
    amount: int
    delay1: int | None = None
    delay2: int | None = None
    event: str | None = None
    raw: str = ""
    encoding: str = "utf-8"

    def to_script_line(self) -> str:
        rest = f"{self.mob_id},{self.amount}"
        if self.delay1 is not None:
            rest += f",{self.delay1}"
            if self.delay2 is not None:
                rest += f",{self.delay2}"
                if self.event:
                    rest += f",{self.event}"
        return f"{self.map},{self.x},{self.y}\t{self.kind}\t{self.name}\t{rest}"


@dataclass
class SpawnDatabase:
    root: Path
    spawns: list[SpawnLine] = field(default_factory=list)
    # file abs path -> (lines list, encoding)
    _files: dict[str, tuple[list[str], str]] = field(default_factory=dict)

    def spawn_dirs(self) -> list[Path]:
        dirs = [
            self.root / "npc" / "pre-re" / "mobs",
            self.root / "npc" / "custom" / "mobs",
        ]
        return [d for d in dirs if d.is_dir()]

    def load(self) -> None:
        self.spawns.clear()
        self._files.clear()
        for d in self.spawn_dirs():
            for path in sorted(d.rglob("*.txt")):
                self._load_file(path)

    def _load_file(self, path: Path) -> None:
        raw = path.read_bytes()
        enc = _detect_encoding(raw)
        if enc == "utf-8-sig":
            text = raw.decode("utf-8-sig")
            enc_write = "utf-8-sig"
        else:
            text = raw.decode(enc)
            enc_write = enc
        lines = text.splitlines(keepends=True)
        abs_path = str(path.resolve())
        self._files[abs_path] = (lines, enc_write)
        for i, line in enumerate(lines):
            stripped = line.rstrip("\r\n")
            if not stripped or stripped.lstrip().startswith("//"):
                continue
            m = _SPAWN_RE.match(stripped)
            if not m:
                continue
            rest = m.group("rest").strip()
            parts = rest.split(",")
            if len(parts) < 2:
                continue
            try:
                mob_id = int(parts[0].strip())
                amount = int(parts[1].strip())
            except ValueError:
                continue
            delay1 = delay2 = None
            event = None
            if len(parts) >= 3 and parts[2].strip() != "":
                try:
                    delay1 = int(parts[2].strip())
                except ValueError:
                    delay1 = None
            if len(parts) >= 4 and parts[3].strip() != "":
                try:
                    delay2 = int(parts[3].strip())
                except ValueError:
                    delay2 = None
            if len(parts) >= 5:
                event = ",".join(parts[4:]).strip() or None
            self.spawns.append(
                SpawnLine(
                    file=abs_path,
                    line_index=i,
                    map=m.group("map").strip(),
                    x=int(m.group("x")),
                    y=int(m.group("y")),
                    kind=m.group("kind"),
                    name=m.group("name").strip(),
                    mob_id=mob_id,
                    amount=amount,
                    delay1=delay1,
                    delay2=delay2,
                    event=event,
                    raw=stripped,
                    encoding=enc_write,
                )
            )

    def maps(self) -> list[str]:
        return sorted({s.map for s in self.spawns})

    def by_map(self, map_name: str) -> list[SpawnLine]:
        return [s for s in self.spawns if s.map == map_name]

    def by_mob(self, mob_id: int) -> list[SpawnLine]:
        return [s for s in self.spawns if s.mob_id == mob_id]

    def update_spawn(self, spawn: SpawnLine) -> str:
        """依 spawn.file / line_index 覆寫該行，回傳完整路徑。"""
        abs_path = spawn.file
        if abs_path not in self._files:
            raise FileNotFoundError(abs_path)
        lines, enc = self._files[abs_path]
        idx = spawn.line_index
        if idx < 0 or idx >= len(lines):
            raise IndexError(f"行號無效: {idx}")
        ending = ""
        old = lines[idx]
        if old.endswith("\r\n"):
            ending = "\r\n"
        elif old.endswith("\n"):
            ending = "\n"
        else:
            ending = "\n"
        lines[idx] = spawn.to_script_line() + ending
        self._write_file(abs_path, lines, enc)
        # 同步記憶體中同檔同索引的 SpawnLine
        for s in self.spawns:
            if s.file == abs_path and s.line_index == idx:
                s.map = spawn.map
                s.x = spawn.x
                s.y = spawn.y
                s.kind = spawn.kind
                s.name = spawn.name
                s.mob_id = spawn.mob_id
                s.amount = spawn.amount
                s.delay1 = spawn.delay1
                s.delay2 = spawn.delay2
                s.event = spawn.event
                s.raw = spawn.to_script_line()
                break
        return abs_path

    def _write_file(self, abs_path: str, lines: list[str], enc: str) -> None:
        text = "".join(lines)
        path = Path(abs_path)
        if enc == "utf-8-sig":
            path.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
        else:
            path.write_bytes(text.encode(enc))
        self._files[abs_path] = (lines, enc)
