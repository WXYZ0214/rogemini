# -*- coding: utf-8 -*-
"""載入／合併／儲存／刪除 mob_db.yml（pre-re + import）。"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .fields import SCALAR_KEYS, SPECIAL_KEYS

# Body 內單一 entry 開頭：兩個空白 + "- Id:"
_ENTRY_START = re.compile(r"^  - Id:\s*(\d+)\s*$", re.M)


def _read_text(path: Path) -> tuple[str, bool]:
    raw = path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    if has_bom:
        raw = raw[3:]
    return raw.decode("utf-8"), has_bom


def _write_text(path: Path, text: str, has_bom: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    if has_bom:
        data = b"\xef\xbb\xbf" + data
    path.write_bytes(data)


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in overlay.items():
        if k in ("Drops", "MvpDrops"):
            # import 有此鍵就整段覆寫（編輯器語意）；與伺服器「補空槽」略異，但存檔時寫完整表單
            out[k] = copy.deepcopy(v)
        elif k in ("Modes", "RaceGroups") and isinstance(v, dict) and isinstance(out.get(k), dict):
            merged = copy.deepcopy(out[k])
            merged.update(v)
            out[k] = merged
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _dump_entry(entry: dict[str, Any]) -> str:
    """將單筆 mob 輸出成 Body 內的 YAML 片段（含前導 '  - '）。"""
    data = copy.deepcopy(entry)
    # 固定鍵順序：Id 先，其餘依常見順序
    ordered: dict[str, Any] = {}
    if "Id" in data:
        ordered["Id"] = data.pop("Id")
    for k in [
        "AegisName", "Name", "JapaneseName", "Level", "Hp", "Sp",
        "BaseExp", "JobExp", "MvpExp", "Attack", "Attack2", "Defense",
        "MagicDefense", "Resistance", "MagicResistance",
        "Str", "Agi", "Vit", "Int", "Dex", "Luk",
        "AttackRange", "SkillRange", "ChaseRange", "Size", "Race",
        "RaceGroups", "Element", "ElementLevel", "WalkSpeed",
        "AttackDelay", "AttackMotion", "DamageMotion", "DamageTaken",
        "Ai", "Class", "Modes", "MvpDrops", "Drops",
    ]:
        if k in data:
            ordered[k] = data.pop(k)
    ordered.update(data)

    dumped = yaml.dump(
        [ordered],
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
        width=120,
    )
    # yaml.dump list → "- Id: ...\n  Name: ..."；改成 Body 縮排「  - Id:」
    lines = dumped.splitlines()
    out_lines: list[str] = []
    for i, line in enumerate(lines):
        if i == 0 and line.startswith("- "):
            out_lines.append("  " + line)
        elif line.startswith("  "):
            out_lines.append("  " + line)  # 再加 2 → 共 4 空白對齊 rAthena
        elif line.strip() == "":
            continue
        else:
            out_lines.append("    " + line)
    # 修正：上面對非首行多加了空白。PyYAML list dump:
    # - Id: 1
    #   Name: x
    # 我們要:
    #   - Id: 1
    #     Name: x
    out_lines = []
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        if i == 0:
            # "- Id: ..." → "  - Id: ..."
            out_lines.append("  " + line)
        else:
            # "  Name: ..." → "    Name: ..."
            if line.startswith("  "):
                out_lines.append("  " + line)
            else:
                out_lines.append("    " + line)
    return "\n".join(out_lines) + "\n"


def _find_body_span(text: str) -> tuple[int, int]:
    """回傳 Body 內容起始／結束字元索引（不含 'Body:' 行本身之後的內容起點）。"""
    m = re.search(r"^Body:\s*$", text, re.M)
    if not m:
        raise ValueError("找不到 Body:")
    start = m.end()
    # 跳過 Body: 後換行
    if start < len(text) and text[start] == "\n":
        start += 1
    # Footer 或檔尾
    fm = re.search(r"^Footer:\s*$", text[start:], re.M)
    end = start + fm.start() if fm else len(text)
    return start, end


def _iter_entry_spans(body: str) -> list[tuple[int, int, int]]:
    """在 Body 文字內找各 entry：(mob_id, start, end) 相對 body。"""
    matches = list(_ENTRY_START.finditer(body))
    spans: list[tuple[int, int, int]] = []
    for i, m in enumerate(matches):
        mob_id = int(m.group(1))
        s = m.start()
        e = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        spans.append((mob_id, s, e))
    return spans


@dataclass
class MobRecord:
    mob_id: int
    data: dict[str, Any]
    in_prere: bool = False
    import_files: list[str] = field(default_factory=list)
    prere_file: str | None = None

    @property
    def source_label(self) -> str:
        if self.in_prere and self.import_files:
            return "兩者"
        if self.import_files:
            return "僅 import"
        return "僅 pre-re"

    @property
    def can_delete(self) -> bool:
        return bool(self.import_files)


class MobDatabase:
    def __init__(self, server_root: Path):
        self.root = Path(server_root).resolve()
        self.prere_path = self.root / "db" / "pre-re" / "mob_db.yml"
        self.import_dir = self.root / "db" / "import"
        self.default_import_path = self.import_dir / "mob_db.yml"
        self.records: dict[int, MobRecord] = {}
        # path -> (text, has_bom, parsed body list cache optional)
        self._file_meta: dict[str, dict[str, Any]] = {}

    def list_mob_db_files(self) -> list[Path]:
        """依伺服器 Footer 近似順序：pre-re → import/mob_db.yml → 其他 import MOB_DB。"""
        files: list[Path] = []
        if self.prere_path.is_file():
            files.append(self.prere_path)
        preferred = self.default_import_path
        others: list[Path] = []
        if self.import_dir.is_dir():
            for p in sorted(self.import_dir.glob("*.yml")):
                if not self._is_mob_db_file(p):
                    continue
                if p.resolve() == preferred.resolve():
                    continue
                others.append(p)
            if preferred.is_file() and self._is_mob_db_file(preferred):
                files.append(preferred)
            files.extend(others)
        return files

    @staticmethod
    def _is_mob_db_file(path: Path) -> bool:
        try:
            # 只掃前 200 行判斷 Type（import/mob_db.yml 註解頭很長，Header 約在第 80 行）
            head = path.read_text(encoding="utf-8", errors="replace").splitlines()[:200]
            text = "\n".join(head)
            return "Type: MOB_DB" in text or "Type:MOB_DB" in text
        except OSError:
            return False

    def load(self) -> None:
        self.records.clear()
        self._file_meta.clear()
        for path in self.list_mob_db_files():
            self._load_file(path)

    def _load_file(self, path: Path) -> None:
        text, has_bom = _read_text(path)
        self._file_meta[str(path.resolve())] = {"text": text, "has_bom": has_bom}
        try:
            doc = yaml.safe_load(text) or {}
        except yaml.YAMLError as e:
            raise RuntimeError(f"YAML 解析失敗: {path}\n{e}") from e
        body = doc.get("Body") or []
        if not isinstance(body, list):
            return
        is_prere = path.resolve() == self.prere_path.resolve()
        abs_path = str(path.resolve())
        for raw in body:
            if not isinstance(raw, dict) or "Id" not in raw:
                continue
            mob_id = int(raw["Id"])
            existing = self.records.get(mob_id)
            if existing is None:
                rec = MobRecord(
                    mob_id=mob_id,
                    data=copy.deepcopy(raw),
                    in_prere=is_prere,
                    import_files=[] if is_prere else [abs_path],
                    prere_file=abs_path if is_prere else None,
                )
                self.records[mob_id] = rec
            else:
                existing.data = _deep_merge(existing.data, raw)
                if is_prere:
                    existing.in_prere = True
                    existing.prere_file = abs_path
                else:
                    if abs_path not in existing.import_files:
                        existing.import_files.append(abs_path)

    def search(self, query: str) -> list[MobRecord]:
        q = (query or "").strip().lower()
        items = list(self.records.values())
        items.sort(key=lambda r: r.mob_id)
        if not q:
            return items
        out: list[MobRecord] = []
        for r in items:
            d = r.data
            hay = " ".join(
                str(x) for x in (
                    r.mob_id,
                    d.get("Name", ""),
                    d.get("JapaneseName", ""),
                    d.get("AegisName", ""),
                )
            ).lower()
            if q in hay:
                out.append(r)
        return out

    def get(self, mob_id: int) -> MobRecord | None:
        return self.records.get(mob_id)

    def save_entry(
        self,
        entry: dict[str, Any],
        target: str,
        *,
        is_new: bool = False,
    ) -> list[str]:
        """
        target: 'import' | 'pre-re'
        回傳本次修改的完整路徑列表。
        新增整隻強制寫 import。
        """
        if "Id" not in entry:
            raise ValueError("缺少 Id")
        mob_id = int(entry["Id"])
        clean = self._clean_entry(entry)

        if is_new or target == "import":
            path = self.default_import_path
            # 若原本只在其他 import 檔有完整資料，仍寫入預設 mob_db.yml；
            # 刪除時會清掉所有 import 檔同 Id。
        elif target == "pre-re":
            path = self.prere_path
        else:
            raise ValueError(f"未知目標: {target}")

        changed = [self._upsert_entry_in_file(path, clean)]
        # 重載以更新記憶體（簡化：只更新該筆）
        self.load()
        return changed

    def delete_import(self, mob_id: int) -> list[str]:
        rec = self.records.get(mob_id)
        if rec is None:
            raise ValueError(f"找不到 Id={mob_id}")
        if not rec.can_delete:
            raise ValueError("僅 pre-re 的魔物不可刪除")
        changed: list[str] = []
        for fp in list(rec.import_files):
            changed.append(self._remove_entry_from_file(Path(fp), mob_id))
        self.load()
        return changed

    def _clean_entry(self, entry: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in entry.items():
            if v is None or v == "":
                continue
            if k in ("Modes", "RaceGroups"):
                if isinstance(v, dict):
                    filtered = {kk: bool(vv) for kk, vv in v.items() if vv}
                    if filtered:
                        out[k] = filtered
                continue
            if k in ("Drops", "MvpDrops"):
                if isinstance(v, list) and v:
                    drops = []
                    for d in v:
                        if not isinstance(d, dict):
                            continue
                        item = str(d.get("Item", "")).strip()
                        if not item:
                            continue
                        row: dict[str, Any] = {"Item": item, "Rate": int(d.get("Rate") or 1)}
                        if d.get("StealProtected"):
                            row["StealProtected"] = True
                        if d.get("RandomOptionGroup"):
                            row["RandomOptionGroup"] = d["RandomOptionGroup"]
                        if d.get("Index") is not None and str(d.get("Index")).strip() != "":
                            row["Index"] = int(d["Index"])
                        drops.append(row)
                    if drops:
                        out[k] = drops
                continue
            if k == "Id":
                out[k] = int(v)
            elif k == "Ai" and str(v).strip().isdigit():
                # map-server 只認兩位數字串（04≠4）；PyYAML 會把 04 讀成整數 4
                out[k] = "%02d" % int(str(v).strip())
            elif k in SCALAR_KEYS or k in SPECIAL_KEYS:
                if isinstance(v, str) and v.isdigit() and k not in (
                    "AegisName", "Name", "JapaneseName", "Size", "Race",
                    "Element", "Ai", "Class",
                ):
                    out[k] = int(v)
                else:
                    out[k] = v
            else:
                out[k] = v
        return out

    def _ensure_file_skeleton(self, path: Path) -> None:
        if path.is_file():
            return
        skeleton = (
            "###########################################################################\n"
            "# Monster Database (MobEditor)\n"
            "###########################################################################\n"
            "\n"
            "Header:\n"
            "  Type: MOB_DB\n"
            "  Version: 3\n"
            "\n"
            "Body:\n"
        )
        _write_text(path, skeleton, has_bom=True)

    def _upsert_entry_in_file(self, path: Path, entry: dict[str, Any]) -> str:
        self._ensure_file_skeleton(path)
        text, has_bom = _read_text(path)
        mob_id = int(entry["Id"])
        body_start, body_end = _find_body_span(text)
        body = text[body_start:body_end]
        spans = _iter_entry_spans(body)
        new_block = _dump_entry(entry)
        found = False
        for eid, s, e in spans:
            if eid == mob_id:
                body = body[:s] + new_block + body[e:]
                found = True
                break
        if not found:
            if body and not body.endswith("\n"):
                body += "\n"
            body += new_block
        new_text = text[:body_start] + body + text[body_end:]
        # 避免雙重 BOM／確保單一 BOM 可選：沿用原檔
        _write_text(path, new_text, has_bom)
        return str(path.resolve())

    def _remove_entry_from_file(self, path: Path, mob_id: int) -> str:
        if not path.is_file():
            return str(path.resolve())
        text, has_bom = _read_text(path)
        body_start, body_end = _find_body_span(text)
        body = text[body_start:body_end]
        spans = _iter_entry_spans(body)
        new_body = body
        for eid, s, e in spans:
            if eid == mob_id:
                new_body = body[:s] + body[e:]
                break
        new_text = text[:body_start] + new_body + text[body_end:]
        _write_text(path, new_text, has_bom)
        return str(path.resolve())
