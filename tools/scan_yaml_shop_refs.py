# -*- coding: utf-8 -*-
"""Scan db/import yml + selected NPC shop lines for missing item ids (quick audit)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IMPORT = ROOT / "db" / "import"


def load_item_ids() -> set[int]:
    ids: set[int] = set()
    pat = re.compile(r"^\s*-\s*Id:\s*(\d+)", re.M)
    for yml in (IMPORT / "item_db.yml", IMPORT / "item_cash.yml"):
        if yml.is_file():
            ids.update(int(m) for m in pat.findall(yml.read_text(encoding="utf-8-sig", errors="replace")))
    return ids


def load_mob_ids() -> set[int]:
    ids: set[int] = set()
    pat = re.compile(r"^\s*-\s*Id:\s*(\d+)", re.M)
    for yml in IMPORT.glob("mob_db*.yml"):
        ids.update(int(m) for m in pat.findall(yml.read_text(encoding="utf-8-sig", errors="replace")))
    return ids


def main() -> int:
    item_ids = load_item_ids()
    mob_ids = load_mob_ids()
    rc = 0
    for y in ("item_combos.yml", "item_cash.yml", "item_properties.yml", "mob_db.yml"):
        path = IMPORT / y
        if not path.is_file():
            print("MISSING", path)
            rc = 1
            continue
        text = path.read_text(encoding="utf-8-sig", errors="replace")
        bad: set[str] = set()
        for m in re.finditer(r"(?:ItemId|item_id)\s*:\s*(\d+)", text, re.I):
            i = int(m.group(1))
            if i and i not in item_ids:
                bad.add(f"item {i}")
        for m in re.finditer(r"(?:MobId|mob_id)\s*:\s*(\d+)", text, re.I):
            i = int(m.group(1))
            if i and i not in mob_ids:
                bad.add(f"mob {i}")
        print(y, "OK" if not bad else f"issues: {sorted(bad)}")
        if bad:
            rc = 1
    shop_files = [
        ROOT / "npc/custom/shop_master.txt",
        ROOT / "npc/custom/技能販售員.txt",
        ROOT / "npc/custom/空間裂縫.txt",
    ]
    for sf in shop_files:
        if not sf.is_file():
            continue
        bad_ids: set[int] = set()
        for line in sf.read_bytes().decode("latin1").splitlines():
            if "\tshop\t" not in line:
                continue
            parts = line.split("\t")
            if len(parts) < 5:
                continue
            for chunk in parts[4].split(","):
                item_s = chunk.strip().split(":")[0].strip()
                if item_s.isdigit() and int(item_s) not in item_ids:
                    bad_ids.add(int(item_s))
        print(sf.name, "shop", "OK" if not bad_ids else sorted(bad_ids))
        if bad_ids:
            rc = 1
    return rc


if __name__ == "__main__":
    sys.exit(main())