# -*- coding: utf-8 -*-
"""載入 item_db（pre-re＋import）供掉落顯示／解析。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class ItemInfo:
    item_id: int
    aegis: str
    name: str
    type_name: str  # Healing / Usable / Weapon / Armor / Card / Etc …


# 快速擷取單筆：Id / AegisName / Name / Type（不整份 yaml.load，加速大檔）
_ENTRY_RE = re.compile(
    r"(?m)^  - Id:\s*(\d+)\s*\n"
    r"(?:(?:    .*\n)*?)"
    r"    AegisName:\s*(\S+)\s*\n"
    r"(?:(?:    .*\n)*?)"
    r"    Name:\s*(.+?)\s*\n"
    r"(?:(?:    .*\n)*?)"
    r"(?:    Type:\s*(\S+)\s*\n)?"
)


def _iter_item_files(server_root: Path) -> list[Path]:
    files: list[Path] = []
    pre = server_root / "db" / "pre-re"
    for name in ("item_db_usable.yml", "item_db_equip.yml", "item_db_etc.yml", "item_db.yml"):
        p = pre / name
        if p.is_file():
            files.append(p)
    # 若有繁中裝備覆寫檔也讀（後載入覆寫）
    zh = pre / "item_db_equip_zh.yml"
    if zh.is_file():
        files.append(zh)
    imp = server_root / "db" / "import" / "item_db.yml"
    if imp.is_file():
        files.append(imp)
    # import 目錄其他 ITEM_DB
    imp_dir = server_root / "db" / "import"
    if imp_dir.is_dir():
        for p in sorted(imp_dir.glob("*.yml")):
            if p.name == "item_db.yml":
                continue
            try:
                head = p.read_text(encoding="utf-8", errors="ignore")[:800]
            except OSError:
                continue
            if "Type: ITEM_DB" in head or "Type:ITEM_DB" in head:
                files.append(p)
    return files


def _parse_file(path: Path) -> list[ItemInfo]:
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        text = path.read_bytes().decode("utf-8", errors="replace")
    out: list[ItemInfo] = []
    # 支援兩種 Body 縮排：equip/etc/import「  - Id:」；usable「- Id:」
    for lead, aegis_indent, name_indent, type_indent in (
        ("  - Id:", r"^    AegisName:", r"^    Name:", r"^    Type:"),
        ("- Id:", r"^  AegisName:", r"^  Name:", r"^  Type:"),
    ):
        parts = re.split(rf"(?m)(?=^{re.escape(lead)}\s*\d+)", text)
        for part in parts:
            m_id = re.match(rf"^{re.escape(lead)}\s*(\d+)\s*$", part, re.M)
            if not m_id:
                continue
            item_id = int(m_id.group(1))
            m_aegis = re.search(rf"(?m){aegis_indent}\s*(\S+)\s*$", part)
            m_name = re.search(rf"(?m){name_indent}\s*(.+?)\s*$", part)
            m_type = re.search(rf"(?m){type_indent}\s*(\S+)\s*$", part)
            if not m_aegis or not m_name:
                continue
            aegis = m_aegis.group(1).strip()
            name = m_name.group(1).strip().strip("\"'")
            type_name = m_type.group(1).strip() if m_type else "Etc"
            out.append(ItemInfo(item_id, aegis, name, type_name))
    return out


class ItemDatabase:
    def __init__(self, server_root: Path):
        self.server_root = server_root
        self.by_id: dict[int, ItemInfo] = {}
        self.by_aegis: dict[str, ItemInfo] = {}
        self.by_aegis_ci: dict[str, ItemInfo] = {}
        self._name_index: list[tuple[str, ItemInfo]] = []

    def load(self) -> None:
        self.by_id.clear()
        self.by_aegis.clear()
        self.by_aegis_ci.clear()
        self._name_index.clear()
        for path in _iter_item_files(self.server_root):
            for info in _parse_file(path):
                self.by_id[info.item_id] = info
                self.by_aegis[info.aegis] = info
                self.by_aegis_ci[info.aegis.lower()] = info
        self._name_index = [(i.name.lower(), i) for i in self.by_id.values()]

    def get_by_aegis(self, aegis: str) -> ItemInfo | None:
        if not aegis:
            return None
        hit = self.by_aegis.get(aegis)
        if hit:
            return hit
        return self.by_aegis_ci.get(aegis.lower())

    def get_by_id(self, item_id: int) -> ItemInfo | None:
        return self.by_id.get(item_id)

    def resolve(self, text: str) -> ItemInfo | None:
        """以 Id／AegisName／繁中名稱解析；精確優先，再模糊。"""
        raw = (text or "").strip()
        if not raw:
            return None
        if raw.isdigit():
            return self.by_id.get(int(raw))
        hit = self.get_by_aegis(raw)
        if hit:
            return hit
        # 精確中文名
        for info in self.by_id.values():
            if info.name == raw:
                return info
        q = raw.lower()
        # Aegis 子字串
        for aegis_l, info in self.by_aegis_ci.items():
            if q in aegis_l:
                return info
        # 中文子字串
        for name_l, info in self._name_index:
            if q in name_l:
                return info
        return None

    def search(self, query: str, limit: int = 30) -> list[ItemInfo]:
        q = (query or "").strip().lower()
        if not q:
            return []
        out: list[ItemInfo] = []
        if q.isdigit():
            info = self.by_id.get(int(q))
            return [info] if info else []
        for info in self.by_id.values():
            if (
                q in str(info.item_id)
                or q in info.aegis.lower()
                or q in info.name.lower()
            ):
                out.append(info)
                if len(out) >= limit:
                    break
        return out

    def display_line(self, aegis_or_id: str) -> str:
        info = self.resolve(aegis_or_id)
        if not info:
            return f"？ {aegis_or_id}"
        return f"{info.item_id}｜{info.name}"
