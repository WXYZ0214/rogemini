# -*- coding: utf-8 -*-
"""道具資料庫：載入／合併／單筆寫入 db/import/item_db.yml（文字置換，BOM 沿用）。"""

from __future__ import annotations

import copy
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


# ---------------------------------------------------------------------------
# 欄位／旗標定義（對齊 rAthena item_db 註解＋本服實際出現的鍵）
# ---------------------------------------------------------------------------

ITEM_SCALAR_FIELDS: list[tuple[str, str, str]] = [
    # key, 繁中標籤, 說明
    ("Id", "道具 ID", "唯一編號。官方道具修改＝寫入 import 覆寫。"),
    ("AegisName", "伺服器名稱", "腳本／查詢用，勿含空白。"),
    ("Name", "顯示名稱", "顯示用名稱（多半為繁中）。"),
    ("Type", "類型", "Healing／Usable／Etc／Weapon／Armor／Card／Petarmor／Delayconsume／Cash／Shadowgear…"),
    ("SubType", "子類型", "武器／彈藥／卡片子類型（如 1hSword）。"),
    ("Buy", "買價", "未指定時為賣價×2。"),
    ("Sell", "賣價", "未指定時為買價÷2。"),
    ("Weight", "重量", "每 10＝1 重量。"),
    ("Attack", "物攻", "武器攻擊力。"),
    ("MagicAttack", "魔攻", "武器魔法攻擊力。"),
    ("Defense", "防禦", "防具防禦力。"),
    ("Range", "射程", "武器攻擊範圍。"),
    ("Slots", "插槽", "可用卡槽數。"),
    ("WeaponLevel", "武器等級", "武器等級。"),
    ("ArmorLevel", "防具等級", "防具等級。"),
    ("EquipLevelMin", "最低裝備等級", "最低可裝備等級。"),
    ("EquipLevelMax", "最高裝備等級", "最高可裝備等級。"),
    ("View", "外觀 View", "外觀貼圖編號。"),
    ("AliasName", "別名 Aegis", "傳給客戶端的替代 AegisName。"),
    ("Gender", "性別", "Both／Male／Female。"),
]

ITEM_BOOL_SCALARS: list[tuple[str, str, str]] = [
    ("Refineable", "可精煉", "Refineable: true/false"),
    ("Gradable", "可評級", "Gradable: true/false"),
]

COMMON_FLAG_KEYS = [
    "BuyingStore",
    "DeadBranch",
    "Container",
    "UniqueId",
    "BindOnEquip",
    "DropAnnounce",
    "NoConsume",
    "DualEquip",
]

FLAG_LABELS = {
    "BuyingStore": "收購商店",
    "DeadBranch": "枯樹枝",
    "Container": "容器",
    "UniqueId": "唯一堆疊",
    "BindOnEquip": "裝備綁定",
    "DropAnnounce": "掉落公告",
    "NoConsume": "使用不消耗",
    "DualEquip": "雙持可裝備",
}

COMMON_TRADE_KEYS = [
    "NoDrop",
    "NoTrade",
    "TradePartner",
    "NoSell",
    "NoCart",
    "NoStorage",
    "NoGuildStorage",
    "NoMail",
    "NoAuction",
]

TRADE_LABELS = {
    "NoDrop": "不可丟棄",
    "NoTrade": "不可交易",
    "TradePartner": "不可交易給伴侶",
    "NoSell": "不可出售",
    "NoCart": "不可入手推車",
    "NoStorage": "不可入倉庫",
    "NoGuildStorage": "不可入公會倉",
    "NoMail": "不可寄信",
    "NoAuction": "不可拍賣",
}

COMMON_NOUSE_KEYS = ["Sitting"]
NOUSE_LABELS = {"Sitting": "坐下時不可用"}

COMMON_STACK_BOOLS = ["Inventory", "Cart", "Storage", "GuildStorage"]
STACK_LABELS = {
    "Inventory": "背包堆疊",
    "Cart": "手推車堆疊",
    "Storage": "倉庫堆疊",
    "GuildStorage": "公會倉堆疊",
}

SCRIPT_KEYS = ("Script", "EquipScript", "UnEquipScript")
NESTED_YAML_KEYS = ("Jobs", "Classes", "Locations")

_ENTRY_INDENTED = re.compile(r"^  - Id:\s*(\d+)\s*$", re.M)
_ENTRY_FLAT = re.compile(r"^- Id:\s*(\d+)\s*$", re.M)

_INDEX_RE_INDENTED = re.compile(
    r"(?m)^  - Id:\s*(\d+)\s*\n"
    r"(?:(?:    .*\n)*?)"
    r"    AegisName:\s*(\S+)\s*\n"
    r"(?:(?:    .*\n)*?)"
    r"    Name:\s*(.+?)\s*\n"
    r"(?:(?:    .*\n)*?)"
    r"(?:    Type:\s*(\S+)\s*\n)?"
)
_INDEX_RE_FLAT = re.compile(
    r"(?m)^- Id:\s*(\d+)\s*\n"
    r"(?:(?:  .*\n)*?)"
    r"  AegisName:\s*(\S+)\s*\n"
    r"(?:(?:  .*\n)*?)"
    r"  Name:\s*(.+?)\s*\n"
    r"(?:(?:  .*\n)*?)"
    r"(?:  Type:\s*(\S+)\s*\n)?"
)


class LiteralStr(str):
    """強制 YAML literal block（|）輸出，避免 Script 被壓成一行字串。"""


def _literal_representer(dumper: yaml.Dumper, data: LiteralStr):
    return dumper.represent_scalar("tag:yaml.org,2002:str", str(data), style="|")


yaml.add_representer(LiteralStr, _literal_representer)


def _read_text(path: Path) -> tuple[str, bool]:
    raw = path.read_bytes()
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    if has_bom:
        raw = raw[3:]
    return raw.decode("utf-8", errors="replace"), has_bom


def _write_text(path: Path, text: str, has_bom: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    if has_bom:
        data = b"\xef\xbb\xbf" + data
    path.write_bytes(data)


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    out = copy.deepcopy(base)
    for k, v in overlay.items():
        if k in SCRIPT_KEYS:
            out[k] = copy.deepcopy(v)
        elif k in ("Flags", "Trade", "NoUse", "Stack", "Delay", "Jobs", "Classes", "Locations") and isinstance(
            v, dict
        ) and isinstance(out.get(k), dict):
            merged = copy.deepcopy(out[k])
            merged.update(v)
            out[k] = merged
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = copy.deepcopy(v)
    return out


def _find_body_span(text: str) -> tuple[int, int]:
    m = re.search(r"^Body:\s*$", text, re.M)
    if not m:
        raise ValueError("找不到 Body:")
    start = m.end()
    if start < len(text) and text[start] == "\n":
        start += 1
    fm = re.search(r"^Footer:\s*$", text[start:], re.M)
    end = start + fm.start() if fm else len(text)
    return start, end


def _entry_pattern_for_body(body: str) -> re.Pattern[str]:
    if _ENTRY_INDENTED.search(body):
        return _ENTRY_INDENTED
    return _ENTRY_FLAT


def _iter_entry_spans(body: str) -> list[tuple[int, int, int]]:
    pat = _entry_pattern_for_body(body)
    matches = list(pat.finditer(body))
    spans: list[tuple[int, int, int]] = []
    for i, m in enumerate(matches):
        item_id = int(m.group(1))
        s = m.start()
        e = matches[i + 1].start() if i + 1 < len(matches) else len(body)
        spans.append((item_id, s, e))
    return spans


def _block_to_fragment(block: str, *, flat: bool) -> str:
    """Body 內 entry 文字 → 可 yaml.safe_load 的 list 片段。"""
    if flat:
        return block
    lines: list[str] = []
    for line in block.splitlines(True):
        if line.startswith("  "):
            lines.append(line[2:])
        else:
            lines.append(line)
    return "".join(lines)


def _parse_entry_block(block: str, *, flat: bool) -> dict[str, Any] | None:
    frag = _block_to_fragment(block, flat=flat)
    try:
        data = yaml.safe_load(frag)
    except yaml.YAMLError:
        return None
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return data[0]
    if isinstance(data, dict) and "Id" in data:
        return data
    return None


def _dump_entry(entry: dict[str, Any]) -> str:
    """輸出 Body 內縮排風格（  - Id: …）。"""
    data = copy.deepcopy(entry)
    for sk in SCRIPT_KEYS:
        if sk in data and isinstance(data[sk], str):
            # 去掉尾端多餘單一換行再包 LiteralStr（yaml | 會自行處理）
            data[sk] = LiteralStr(data[sk].rstrip("\n") + "\n") if data[sk] else LiteralStr("")

    ordered: dict[str, Any] = {}
    key_order = [
        "Id",
        "AegisName",
        "Name",
        "Type",
        "SubType",
        "Buy",
        "Sell",
        "Weight",
        "Attack",
        "MagicAttack",
        "Defense",
        "Range",
        "Slots",
        "Jobs",
        "Classes",
        "Gender",
        "Locations",
        "WeaponLevel",
        "ArmorLevel",
        "EquipLevelMin",
        "EquipLevelMax",
        "Refineable",
        "Gradable",
        "View",
        "AliasName",
        "Flags",
        "Delay",
        "Stack",
        "NoUse",
        "Trade",
        "Script",
        "EquipScript",
        "UnEquipScript",
    ]
    if "Id" in data:
        ordered["Id"] = data.pop("Id")
    for k in key_order:
        if k == "Id":
            continue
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
    lines = dumped.splitlines()
    out_lines: list[str] = []
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        if i == 0:
            out_lines.append("  " + line)
        else:
            if line.startswith("  "):
                out_lines.append("  " + line)
            else:
                out_lines.append("    " + line)
    return "\n".join(out_lines) + "\n"


def dump_nested_yaml(value: Any) -> str:
    """表單「進階 YAML」用：把 dict／純量印成可編輯文字。"""
    if value is None or value == "":
        return ""
    if isinstance(value, str):
        return value
    return yaml.dump(value, allow_unicode=True, default_flow_style=False, sort_keys=False).rstrip() + "\n"


def load_nested_yaml(text: str) -> Any:
    raw = (text or "").strip()
    if not raw:
        return None
    return yaml.safe_load(raw)


@dataclass
class ItemIndexEntry:
    item_id: int
    aegis: str
    name: str
    type_name: str
    in_prere: bool = False
    import_files: list[str] = field(default_factory=list)
    prere_files: list[str] = field(default_factory=list)

    @property
    def source_label(self) -> str:
        if self.in_prere and self.import_files:
            return "兩者"
        if self.import_files:
            return "僅 IMPORT"
        return "僅 PRE-RE"


@dataclass
class ItemRecord:
    item_id: int
    data: dict[str, Any]
    in_prere: bool = False
    import_files: list[str] = field(default_factory=list)
    prere_files: list[str] = field(default_factory=list)

    @property
    def source_label(self) -> str:
        if self.in_prere and self.import_files:
            return "兩者"
        if self.import_files:
            return "僅 IMPORT"
        return "僅 PRE-RE"

    @property
    def can_delete_import(self) -> bool:
        return bool(self.import_files)


class ItemEditDatabase:
    """合併 pre-re＋import；寫入只動 db/import/item_db.yml。"""

    def __init__(self, server_root: Path):
        self.root = Path(server_root).resolve()
        self.import_path = self.root / "db" / "import" / "item_db.yml"
        self.index: dict[int, ItemIndexEntry] = {}
        self._file_meta: dict[str, dict[str, Any]] = {}
        # path -> list[(id, start, end)] relative to full text? store body spans cache
        self._file_spans: dict[str, list[tuple[int, int, int, bool]]] = {}
        # path -> body_start absolute in text
        self._body_starts: dict[str, int] = {}
        self._parsed_cache: dict[int, ItemRecord] = {}

    def list_item_files(self) -> list[Path]:
        files: list[Path] = []
        pre = self.root / "db" / "pre-re"
        for name in ("item_db_usable.yml", "item_db_equip.yml", "item_db_etc.yml", "item_db.yml"):
            p = pre / name
            if p.is_file():
                files.append(p)
        zh = pre / "item_db_equip_zh.yml"
        if zh.is_file():
            files.append(zh)
        if self.import_path.is_file():
            files.append(self.import_path)
        imp_dir = self.root / "db" / "import"
        if imp_dir.is_dir():
            for p in sorted(imp_dir.glob("*.yml")):
                if p.resolve() == self.import_path.resolve():
                    continue
                try:
                    head = p.read_text(encoding="utf-8", errors="ignore")[:800]
                except OSError:
                    continue
                if "Type: ITEM_DB" in head or "Type:ITEM_DB" in head:
                    files.append(p)
        return files

    def load(self) -> None:
        self.index.clear()
        self._file_meta.clear()
        self._file_spans.clear()
        self._body_starts.clear()
        self._parsed_cache.clear()
        for path in self.list_item_files():
            self._index_file(path)

    def _is_prere(self, path: Path) -> bool:
        try:
            return path.resolve().parent.resolve() == (self.root / "db" / "pre-re").resolve()
        except OSError:
            return "pre-re" in str(path).replace("\\", "/")

    def _index_file(self, path: Path) -> None:
        text, has_bom = _read_text(path)
        abs_path = str(path.resolve())
        self._file_meta[abs_path] = {"text": text, "has_bom": has_bom}
        try:
            body_start, body_end = _find_body_span(text)
        except ValueError:
            return
        body = text[body_start:body_end]
        self._body_starts[abs_path] = body_start
        flat = _entry_pattern_for_body(body) is _ENTRY_FLAT
        spans = _iter_entry_spans(body)
        self._file_spans[abs_path] = [(iid, s, e, flat) for iid, s, e in spans]

        # 快速索引名稱（兩種縮排）
        for rx in (_INDEX_RE_INDENTED, _INDEX_RE_FLAT):
            for m in rx.finditer(body):
                item_id = int(m.group(1))
                aegis = m.group(2).strip()
                name = m.group(3).strip().strip("\"'")
                type_name = (m.group(4) or "Etc").strip() if m.lastindex and m.lastindex >= 4 else "Etc"
                if not type_name:
                    type_name = "Etc"
                self._upsert_index(item_id, aegis, name, type_name, abs_path, self._is_prere(path))

        # 補漏：regex 沒抓到 Name 的仍建空索引
        for iid, _s, _e, _flat in self._file_spans[abs_path]:
            if iid not in self.index:
                self._upsert_index(iid, "", "", "Etc", abs_path, self._is_prere(path))

    def _upsert_index(
        self,
        item_id: int,
        aegis: str,
        name: str,
        type_name: str,
        abs_path: str,
        is_prere: bool,
    ) -> None:
        rec = self.index.get(item_id)
        if rec is None:
            self.index[item_id] = ItemIndexEntry(
                item_id=item_id,
                aegis=aegis,
                name=name,
                type_name=type_name,
                in_prere=is_prere,
                import_files=[] if is_prere else [abs_path],
                prere_files=[abs_path] if is_prere else [],
            )
            return
        if aegis:
            rec.aegis = aegis
        if name:
            rec.name = name
        if type_name and type_name != "Etc":
            rec.type_name = type_name
        elif type_name and not rec.type_name:
            rec.type_name = type_name
        if is_prere:
            rec.in_prere = True
            if abs_path not in rec.prere_files:
                rec.prere_files.append(abs_path)
        else:
            if abs_path not in rec.import_files:
                rec.import_files.append(abs_path)

    def search(self, query: str) -> list[ItemIndexEntry]:
        q = (query or "").strip().lower()
        items = sorted(self.index.values(), key=lambda r: r.item_id)
        if not q:
            return items
        out: list[ItemIndexEntry] = []
        for r in items:
            hay = f"{r.item_id} {r.aegis} {r.name} {r.type_name}".lower()
            if q in hay:
                out.append(r)
        return out

    def get_index(self, item_id: int) -> ItemIndexEntry | None:
        return self.index.get(item_id)

    def get(self, item_id: int, *, force: bool = False) -> ItemRecord | None:
        if not force and item_id in self._parsed_cache:
            return self._parsed_cache[item_id]
        idx = self.index.get(item_id)
        if idx is None:
            return None
        merged: dict[str, Any] | None = None
        # pre-re 先、import 後
        paths = list(idx.prere_files) + list(idx.import_files)
        for abs_path in paths:
            meta = self._file_meta.get(abs_path)
            spans = self._file_spans.get(abs_path) or []
            if not meta:
                continue
            text = meta["text"]
            body_start = self._body_starts.get(abs_path, 0)
            for eid, s, e, flat in spans:
                if eid != item_id:
                    continue
                block = text[body_start + s : body_start + e]
                parsed = _parse_entry_block(block, flat=flat)
                if parsed is None:
                    continue
                if merged is None:
                    merged = copy.deepcopy(parsed)
                else:
                    merged = _deep_merge(merged, parsed)
                break
        if merged is None:
            return None
        rec = ItemRecord(
            item_id=item_id,
            data=merged,
            in_prere=idx.in_prere,
            import_files=list(idx.import_files),
            prere_files=list(idx.prere_files),
        )
        self._parsed_cache[item_id] = rec
        return rec

    def _clean_entry(self, entry: dict[str, Any]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        int_keys = {
            "Id",
            "Buy",
            "Sell",
            "Weight",
            "Attack",
            "MagicAttack",
            "Defense",
            "Range",
            "Slots",
            "WeaponLevel",
            "ArmorLevel",
            "EquipLevelMin",
            "EquipLevelMax",
            "View",
        }
        for k, v in entry.items():
            if v is None or v == "":
                continue
            if k == "Id":
                out[k] = int(v)
                continue
            if k in ("Flags", "Trade", "NoUse") and isinstance(v, dict):
                filtered: dict[str, Any] = {}
                for kk, vv in v.items():
                    if kk == "Override":
                        try:
                            filtered[kk] = int(vv)
                        except (TypeError, ValueError):
                            if vv not in (None, ""):
                                filtered[kk] = vv
                    elif kk == "DropEffect":
                        if vv not in (None, "", False):
                            filtered[kk] = vv
                    elif vv:
                        filtered[kk] = True
                if filtered:
                    out[k] = filtered
                continue
            if k == "Delay" and isinstance(v, dict):
                delay: dict[str, Any] = {}
                if v.get("Duration") not in (None, ""):
                    try:
                        delay["Duration"] = int(v["Duration"])
                    except (TypeError, ValueError):
                        delay["Duration"] = v["Duration"]
                if v.get("Status"):
                    delay["Status"] = str(v["Status"])
                if delay:
                    out[k] = delay
                continue
            if k == "Stack" and isinstance(v, dict):
                stack: dict[str, Any] = {}
                if v.get("Amount") not in (None, ""):
                    try:
                        stack["Amount"] = int(v["Amount"])
                    except (TypeError, ValueError):
                        stack["Amount"] = v["Amount"]
                for bk in COMMON_STACK_BOOLS:
                    if v.get(bk):
                        stack[bk] = True
                if stack:
                    out[k] = stack
                continue
            if k in ("Jobs", "Classes", "Locations") and isinstance(v, dict):
                filtered = {kk: True for kk, vv in v.items() if vv}
                if filtered:
                    out[k] = filtered
                continue
            if k in SCRIPT_KEYS:
                if isinstance(v, str) and v.strip():
                    out[k] = v
                continue
            if k in ("Refineable", "Gradable"):
                if isinstance(v, bool):
                    if v:
                        out[k] = True
                elif str(v).strip().lower() in ("1", "true", "yes"):
                    out[k] = True
                continue
            if k in int_keys:
                try:
                    out[k] = int(v)
                except (TypeError, ValueError):
                    out[k] = v
                continue
            out[k] = v
        return out

    def _ensure_import_skeleton(self) -> None:
        if self.import_path.is_file():
            return
        skeleton = (
            "###########################################################################\n"
            "# Item Database (MobEditor)\n"
            "###########################################################################\n"
            "\n"
            "Header:\n"
            "  Type: ITEM_DB\n"
            "  Version: 3\n"
            "\n"
            "Body:\n"
        )
        _write_text(self.import_path, skeleton, has_bom=True)

    def save_to_import(self, entry: dict[str, Any]) -> str:
        """單筆寫入 db/import/item_db.yml；回傳完整路徑。"""
        if "Id" not in entry:
            raise ValueError("缺少 Id")
        clean = self._clean_entry(entry)
        self._ensure_import_skeleton()
        text, has_bom = _read_text(self.import_path)
        item_id = int(clean["Id"])
        body_start, body_end = _find_body_span(text)
        body = text[body_start:body_end]
        spans = _iter_entry_spans(body)
        new_block = _dump_entry(clean)
        found = False
        for eid, s, e in spans:
            if eid == item_id:
                body = body[:s] + new_block + body[e:]
                found = True
                break
        if not found:
            if body and not body.endswith("\n"):
                body += "\n"
            body += new_block
        new_text = text[:body_start] + body + text[body_end:]
        _write_text(self.import_path, new_text, has_bom)
        self.load()
        return str(self.import_path.resolve())

    def delete_from_import(self, item_id: int) -> list[str]:
        idx = self.index.get(item_id)
        if idx is None or not idx.import_files:
            raise ValueError(f"Id={item_id} 沒有 import 覆寫可刪")
        changed: list[str] = []
        for fp in list(idx.import_files):
            path = Path(fp)
            if not path.is_file():
                continue
            text, has_bom = _read_text(path)
            body_start, body_end = _find_body_span(text)
            body = text[body_start:body_end]
            spans = _iter_entry_spans(body)
            new_body = body
            for eid, s, e in spans:
                if eid == item_id:
                    new_body = body[:s] + body[e:]
                    break
            new_text = text[:body_start] + new_body + text[body_end:]
            _write_text(path, new_text, has_bom)
            changed.append(str(path.resolve()))
        self.load()
        return changed


def find_mobs_dropping_item(
    mob_records: dict[int, Any],
    *,
    item_id: int,
    aegis: str,
) -> list[tuple[int, str, str, int, str]]:
    """
    掃已載入 mob_db，回傳 (mob_id, mob_name, kind, rate, item_ref)。
    kind = Drops / MvpDrops
    """
    aegis_l = (aegis or "").lower()
    id_s = str(item_id)
    out: list[tuple[int, str, str, int, str]] = []
    for mob_id, rec in mob_records.items():
        data = getattr(rec, "data", rec) if not isinstance(rec, dict) else rec
        if not isinstance(data, dict):
            data = getattr(rec, "data", {})
        name = str(data.get("Name") or data.get("JapaneseName") or "")
        for kind in ("Drops", "MvpDrops"):
            for d in data.get(kind) or []:
                if not isinstance(d, dict):
                    continue
                item = str(d.get("Item", "")).strip()
                if not item:
                    continue
                hit = item == id_s or item.lower() == aegis_l
                if not hit:
                    continue
                try:
                    rate = int(d.get("Rate") or 0)
                except (TypeError, ValueError):
                    rate = 0
                out.append((int(mob_id), name, kind, rate, item))
    out.sort(key=lambda x: (x[0], x[2]))
    return out
