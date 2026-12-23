# -*- coding: utf-8 -*-
"""Scan item_db*.yml and write ID\\tName TSV for headgear lists.

Priority (first Id wins):
  1. db/pre-re/item_db_*_zh.yml
  2. db/import/item_db.yml
  3. other db/**/item_db*.yml (pre-re before re)
"""
from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "db"
OUT = Path(__file__).resolve().parent / "_item_zh_names.tsv"

# Body 格式：`  - Id:` / `    Name:`；扁平格式：`- Id:` / `  Name:`
NAME_RE = re.compile(r"(?m)^ {2,4}Name:\s*(.+?)\s*$")
COSTUME_LOC_RE = re.compile(
    r"Costume_Head_Top|Costume_Head_Mid|Costume_Head_Low|Costume_Garment"
)
CJK_RE = re.compile(r"[\u4e00-\u9fff]")
ID_SPLIT_RE = re.compile(r"(?m)^ {0,2}- Id:\s*")


def fallback_key(p: Path) -> tuple:
    s = p.as_posix().lower()
    if "/pre-re/" in s:
        return (0, s)
    if "/import-tmpl/" in s:
        return (1, s)
    if "/pandas/" in s:
        return (2, s)
    if s.endswith("/db/item_db.yml") or s.endswith("/item_db.yml") and "/re/" not in s:
        return (3, s)
    if "/re/" in s:
        return (9, s)
    return (5, s)


def strip_quotes(name: str) -> str:
    if len(name) >= 2 and name[0] == name[-1] and name[0] in "\"'":
        return name[1:-1]
    return name


def parse_file(path: Path, label: str, names: dict[int, str], source: dict[int, str], stats: Counter):
    if not path.exists():
        print(f"SKIP missing: {path}")
        return set()

    text = path.read_text(encoding="utf-8", errors="replace")
    parts = ID_SPLIT_RE.split(text)
    seen = 0
    added = 0
    costume_ids: set[int] = set()

    for part in parts[1:]:
        m = re.match(r"(\d+)", part)
        if not m:
            continue
        iid = int(m.group(1))
        nm = NAME_RE.search(part)
        if not nm:
            continue
        name = strip_quotes(nm.group(1).strip())
        seen += 1
        if COSTUME_LOC_RE.search(part):
            costume_ids.add(iid)
        if iid in names:
            continue
        names[iid] = name
        source[iid] = label
        added += 1

    stats[label] = added
    print(f"{label}: entries={seen}, new={added}, costumes_in_file={len(costume_ids)}")
    return costume_ids


def main() -> None:
    tier1 = [
        DB / "pre-re" / "item_db_equip_zh.yml",
        DB / "pre-re" / "item_db_etc_zh.yml",
        DB / "pre-re" / "item_db_usable_zh.yml",
    ]
    tier2 = [DB / "import" / "item_db.yml"]

    used = {p.resolve() for p in tier1 + tier2 if p.exists()}
    tier3 = sorted(
        (p for p in DB.rglob("item_db*.yml") if p.resolve() not in used),
        key=fallback_key,
    )

    names: dict[int, str] = {}
    source: dict[int, str] = {}
    stats: Counter = Counter()
    all_costume: set[int] = set()

    print("=== Tier 1 (zh) ===")
    for p in tier1:
        all_costume |= parse_file(p, f"zh:{p.name}", names, source, stats)

    print("=== Tier 2 (import) ===")
    for p in tier2:
        all_costume |= parse_file(p, f"import:{p.name}", names, source, stats)

    print("=== Tier 3 (fallback) ===")
    for p in tier3:
        rel = p.relative_to(DB).as_posix()
        all_costume |= parse_file(p, f"fb:{rel}", names, source, stats)

    lines = [f"{iid}\t{names[iid]}" for iid in sorted(names)]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    costume_named = [iid for iid in all_costume if iid in names]
    costume_cjk = [iid for iid in costume_named if CJK_RE.search(names[iid])]
    costume_non_cjk = [iid for iid in costume_named if not CJK_RE.search(names[iid])]

    imp = DB / "import" / "item_db.yml"
    imp_costume: set[int] = set()
    if imp.exists():
        for part in ID_SPLIT_RE.split(imp.read_text(encoding="utf-8", errors="replace"))[1:]:
            m = re.match(r"(\d+)", part)
            if not m:
                continue
            iid = int(m.group(1))
            if COSTUME_LOC_RE.search(part):
                imp_costume.add(iid)

    imp_cjk = sum(1 for iid in imp_costume if iid in names and CJK_RE.search(names[iid]))
    imp_any = sum(1 for iid in imp_costume if iid in names)

    # Source mix for final names
    src_counts = Counter(source.values())

    print("=== SUMMARY ===")
    print(f"Total unique IDs: {len(names)}")
    print(f"Output: {OUT} ({OUT.stat().st_size} bytes)")
    print(f"All Costume_* across sources: {len(all_costume)}")
    print(f"  with name in TSV: {len(costume_named)}")
    print(f"  with CJK name: {len(costume_cjk)}")
    print(f"  without CJK: {len(costume_non_cjk)}")
    print(f"import Costume_*: {len(imp_costume)}, named={imp_any}, CJK={imp_cjk}")
    print("Final name sources:")
    for k, v in src_counts.most_common():
        print(f"  {k}: {v}")
    print("Sample non-CJK Costume (up to 15):")
    for iid in sorted(costume_non_cjk)[:15]:
        print(f"  {iid}\t{names[iid]}\tfrom={source.get(iid)}")


if __name__ == "__main__":
    main()
