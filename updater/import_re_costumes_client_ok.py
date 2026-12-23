# -*- coding: utf-8 -*-
"""
Import R-version Costume items that exist on client (resource OK)
into Pre-Re db/import/item_db.yml (+ import-tmpl).
"""
from __future__ import annotations

import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
KAI = Path(r"C:\Users\adi\Desktop\開服")
CLIENT = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub")
RE_EQUIP = ROOT / "db" / "re" / "item_db_equip.yml"
PRE_FILES = [
    ROOT / "db" / "pre-re" / "item_db_equip.yml",
    ROOT / "db" / "pre-re" / "item_db_usable.yml",
    ROOT / "db" / "pre-re" / "item_db_etc.yml",
]
IMPORT = ROOT / "db" / "import" / "item_db.yml"
IMPORT_TMPL = ROOT / "db" / "import-tmpl" / "item_db.yml"

LOC_KEYS = (
    "Costume_Head_Top",
    "Costume_Head_Mid",
    "Costume_Head_Low",
    "Costume_Garment",
)

IR = re.compile(r'(?<![A-Za-z])identifiedResourceName\s*=\s*"([^"]*)"')
MARKER_BEGIN = "# === BEGIN AutoImport RE Costumes (client OK)"
MARKER_END = "# === END AutoImport RE Costumes"


def split_items(text: str) -> dict[int, str]:
    """Return id -> full YAML block including '  - Id: N'."""
    parts = re.split(r"(?m)^(  - Id:\s*)", text)
    # parts[0]=preamble, then (prefix, rest)* 
    out = {}
    i = 1
    while i + 1 < len(parts):
        prefix = parts[i]  # '  - Id: '
        rest = parts[i + 1]
        m = re.match(r"(\d+)(.*)$", rest, re.S)
        if not m:
            i += 2
            continue
        iid = int(m.group(1))
        body = m.group(2)
        # body continues until end of this split piece
        block = f"{prefix}{iid}{body}"
        # trim trailing whitespace but keep final newline later
        out[iid] = block.rstrip() + "\n"
        i += 2
    return out


def is_costume_block(block: str) -> bool:
    return any(re.search(rf"(?m)^      {k}:\s*true", block) for k in LOC_KEYS)


def load_client_ok() -> set[int]:
    t = CLIENT.read_bytes().decode("latin-1")
    matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", t))
    ok = set()
    for i, m in enumerate(matches):
        iid = int(m.group(1))
        end = matches[i + 1].start() if i + 1 < len(matches) else min(len(t), m.start() + 3500)
        b = t[m.start() : end]
        ir = IR.search(b)
        if ir and ir.group(1) != "":
            ok.add(iid)
    return ok


def load_existing_ids() -> dict[int, str]:
    """id -> source label for pre-re + current import (excluding our auto block)."""
    found = {}
    for f in PRE_FILES:
        if not f.exists():
            continue
        for iid in split_items(f.read_text(encoding="utf-8", errors="replace")):
            found[iid] = f.name
    if IMPORT.exists():
        text = IMPORT.read_text(encoding="utf-8-sig", errors="replace")
        # strip previous auto block for conflict consideration of "manual" import
        text_wo = strip_auto_block(text)
        for iid in split_items(text_wo):
            found[iid] = "import(manual)"
    return found


def strip_auto_block(text: str) -> str:
    begin = text.find(MARKER_BEGIN)
    if begin < 0:
        return text
    end = text.find(MARKER_END)
    if end < 0:
        return text[:begin].rstrip() + "\n"
    end = text.find("\n", end)
    if end < 0:
        return text[:begin].rstrip() + "\n"
    return text[:begin].rstrip() + "\n" + text[end + 1 :].lstrip()


def write_bom(path: Path, text: str) -> None:
    if text.startswith("\ufeff"):
        text = text.lstrip("\ufeff")
    path.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))


def main():
    print("Loading RE equip...")
    re_items = split_items(RE_EQUIP.read_text(encoding="utf-8", errors="replace"))
    re_costumes = {iid: blk for iid, blk in re_items.items() if is_costume_block(blk)}
    print(f"RE costumes: {len(re_costumes)}")

    print("Loading client OK ids...")
    client_ok = load_client_ok()
    print(f"Client resource OK ids: {len(client_ok)}")

    candidates = sorted(iid for iid in re_costumes if iid in client_ok)
    print(f"RE costume ∩ client OK: {len(candidates)}")

    existing = load_existing_ids()
    skip_conflict = []
    to_add = []
    for iid in candidates:
        if iid in existing:
            skip_conflict.append((iid, existing[iid]))
        else:
            to_add.append(iid)
    print(f"Add: {len(to_add)}  Skip conflict with pre-re/import: {len(skip_conflict)}")

    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    header = (
        f"\n{MARKER_BEGIN} {ts} ===\n"
        f"# Count: {len(to_add)} (skipped conflicts: {len(skip_conflict)})\n"
        f"# Source: db/re/item_db_equip.yml Costume_* where client iteminfo resource OK\n"
        f"# Do not edit by hand inside this block; re-run updater/import_re_costumes_client_ok.py\n"
    )
    footer = f"{MARKER_END}\n"

    body_parts = [header]
    for iid in to_add:
        body_parts.append(re_costumes[iid])
        if not body_parts[-1].endswith("\n"):
            body_parts[-1] += "\n"
    body_parts.append(footer)
    auto_block = "".join(body_parts)

    # Backup import
    bak = IMPORT.with_suffix(IMPORT.suffix + f".backup_re_costume_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    shutil.copy2(IMPORT, bak)
    print(f"backup -> {bak.name}")

    base = strip_auto_block(IMPORT.read_text(encoding="utf-8-sig", errors="replace")).rstrip() + "\n"
    new_text = base + "\n" + auto_block
    write_bom(IMPORT, new_text)
    # verify BOM
    b = IMPORT.read_bytes()
    assert b[:3] == b"\xef\xbb\xbf" and b[3:4] == b"#", b[:8].hex()
    assert new_text.count("  - Id:") >= len(to_add)

    # tmpl
    bak2 = IMPORT_TMPL.with_suffix(IMPORT_TMPL.suffix + f".backup_re_costume_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    shutil.copy2(IMPORT_TMPL, bak2)
    base2 = strip_auto_block(IMPORT_TMPL.read_text(encoding="utf-8-sig", errors="replace")).rstrip() + "\n"
    write_bom(IMPORT_TMPL, base2 + "\n" + auto_block)

    # sync 開服
    for rel in ("import", "import-tmpl"):
        src = ROOT / "db" / rel / "item_db.yml"
        dst = KAI / "db" / rel / "item_db.yml"
        if dst.parent.exists():
            shutil.copy2(src, dst)
            print("synced", dst)

    # report
    report = ROOT / "服飾_R版匯入PreRe報告.md"
    lines = [
        "# R 版服飾匯入 Pre-Re 報告",
        "",
        f"> {ts}",
        "",
        "## 結果",
        "",
        f"| 項目 | 數量 |",
        f"|------|------|",
        f"| R 版 Costume ∩ 客戶端資源 OK | {len(candidates)} |",
        f"| 已寫入 import | {len(to_add)} |",
        f"| 因 ID 已存在於 Pre-Re／既有 import 而跳過 | {len(skip_conflict)} |",
        "",
        "## 使用方式",
        "",
        "- 遊戲內 `@reloaditemdb`（或重開 map-server）",
        "- 區塊標記：`BEGIN/END AutoImport RE Costumes`",
        "",
    ]
    if skip_conflict:
        lines += [
            "## 跳過（ID 衝突）",
            "",
            "| ID | 既有來源 |",
            "|----|----------|",
        ]
        for iid, src in skip_conflict[:200]:
            lines.append(f"| {iid} | `{src}` |")
        if len(skip_conflict) > 200:
            lines.append(f"| … | 其餘 {len(skip_conflict) - 200} 筆 |")
        lines.append("")
    lines += [
        "## 已匯入 ID（摘要）",
        "",
        f"共 {len(to_add)} 筆，ID 範圍 {to_add[0]}～{to_add[-1]}。" if to_add else "（無）",
        "",
    ]
    report.write_text("\n".join(lines), encoding="utf-8")
    print(f"report -> {report}")
    print("DONE")


if __name__ == "__main__":
    main()
