# -*- coding: utf-8 -*-
"""
Fill remaining empty resource names in iteminfo_sak.lub with type-based defaults
so freero never loads texture\\...\\item\\.bmp (empty filename).
Latin-1 1:1 safe.
"""
import re
import shutil
from datetime import datetime
from pathlib import Path

ITEMINFO = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub")
DB_FILES = [
    Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\db\pre-re\item_db_equip.yml"),
    Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\db\pre-re\item_db_usable.yml"),
    Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\db\pre-re\item_db_etc.yml"),
    Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\db\import-tmpl\item_db.yml"),
]
REPORT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\updater\_empty_res_defaults.txt")

# Donor item IDs that have known-good resource sprites (official)
DEFAULT_DONOR = {
    "2hSword": 1163,
    "1hSword": 1108,
    "Dagger": 1208,
    "1hAxe": 1301,
    "2hAxe": 1360,
    "1hSpear": 1407,
    "2hSpear": 1410,
    "Bow": 1705,
    "Knuckle": 1807,
    "Instrument": 1907,
    "Whip": 1956,
    "Book": 1550,
    "Mace": 1504,
    "Staff": 1602,
    "Katar": 1251,
    "Armor": 2301,
    "Garment": 2501,
    "Shoes": 2401,
    "Shield": 2101,
    "Headgear": 2201,
    "Weapon": 1108,
    "Card": 4001,
    "Healing": 501,
    "Usable": 501,
    "Etc": 512,
    "Ammo": 1750,
    "Delayconsume": 501,
    "Cash": 501,
    "Petegg": 9001,
    "Petarmor": 10001,
}


def parse_iteminfo(text):
    blocks = {}
    matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", text))
    for i, m in enumerate(matches):
        iid = int(m.group(1))
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        block = text[start:end]
        idn = re.search(r'identifiedResourceName\s*=\s*"([^"]*)"', block)
        udn = re.search(r'unidentifiedResourceName\s*=\s*"([^"]*)"', block)
        blocks[iid] = {
            "start": start,
            "end": end,
            "idRes": idn.group(1) if idn else None,
            "udRes": udn.group(1) if udn else None,
            "has_id": idn is not None,
            "has_ud": udn is not None,
        }
    return blocks


def parse_db():
    db = {}
    for f in DB_FILES:
        if not f.exists():
            continue
        raw = f.read_text(encoding="utf-8", errors="replace")
        for p in re.split(r"\n  - Id: ", raw)[1:]:
            m = re.match(r"(\d+)", p)
            if not m:
                continue
            iid = int(m.group(1))
            block = "\n".join(p.splitlines()[:100])
            subtype = re.search(r"SubType: (\S+)", block)
            itype = re.search(r"Type: (\S+)", block)
            locs = re.findall(r"^\s{6}(\w+):\s*true", block, re.M)
            db[iid] = {
                "subtype": subtype.group(1) if subtype else "",
                "type": itype.group(1) if itype else "",
                "locs": locs,
            }
    return db


def pick_donor_id(info, blocks):
    st = info.get("subtype") or ""
    ty = info.get("type") or ""
    locs = info.get("locs") or []

    order = []
    if st in DEFAULT_DONOR and DEFAULT_DONOR[st]:
        order.append(DEFAULT_DONOR[st])
    if ty == "Weapon":
        order.append(DEFAULT_DONOR["Weapon"])
    if ty == "Armor":
        if "Head_Top" in locs or "Head_Mid" in locs or "Head_Low" in locs:
            order.append(DEFAULT_DONOR["Headgear"])
        elif "Garment" in locs:
            order.append(DEFAULT_DONOR["Garment"])
        elif "Shoes" in locs:
            order.append(DEFAULT_DONOR["Shoes"])
        elif "Left_Hand" in locs:
            order.append(DEFAULT_DONOR["Shield"])
        else:
            order.append(DEFAULT_DONOR["Armor"])
    if ty in DEFAULT_DONOR and DEFAULT_DONOR[ty]:
        order.append(DEFAULT_DONOR[ty])
    # always last resort apple / red potion
    order.extend([512, 501, 1108])

    for did in order:
        if did and did in blocks and blocks[did]["idRes"]:
            return did
    # any non-empty in file
    for iid, b in blocks.items():
        if b["idRes"]:
            return iid
    return None


def apply_fix(text, blocks, iid, donor_id):
    b = blocks[iid]
    d = blocks[donor_id]
    id_res = d["idRes"] or ""
    ud_res = d["udRes"] or id_res
    if not id_res:
        return text, False

    start, end = b["start"], b["end"]
    block = text[start:end]
    new_block = block
    changed = False

    def repl(block_s, field, new_val, only_if_empty=True):
        nonlocal changed
        pat = re.compile(rf'({field}\s*=\s*")([^"]*)(")')
        m = pat.search(block_s)
        if not m:
            return block_s
        old = m.group(2)
        if only_if_empty and old != "":
            return block_s
        if old == new_val:
            return block_s
        changed = True
        return pat.sub(rf"\1{new_val}\3", block_s, count=1)

    if b["has_id"] and b["idRes"] == "":
        new_block = repl(new_block, "identifiedResourceName", id_res)
    if b["has_ud"] and b["udRes"] == "":
        new_block = repl(new_block, "unidentifiedResourceName", ud_res)

    if not changed:
        return text, False
    return text[:start] + new_block + text[end:], True


def main():
    raw = ITEMINFO.read_bytes()
    text = raw.decode("latin-1")
    blocks = parse_iteminfo(text)
    db = parse_db()

    empty = [
        iid
        for iid, b in sorted(blocks.items())
        if (b["idRes"] == "" or b["udRes"] == "") and iid in db
    ]

    bak = ITEMINFO.with_name(
        ITEMINFO.name + f".backup_def_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    )
    shutil.copy2(ITEMINFO, bak)

    applied = []
    for iid in sorted(empty, key=lambda x: blocks[x]["start"], reverse=True):
        donor = pick_donor_id(db[iid], blocks)
        if not donor:
            continue
        text2, ok = apply_fix(text, blocks, iid, donor)
        if ok:
            text = text2
            applied.append((iid, donor, db[iid]["type"], db[iid]["subtype"]))

    ITEMINFO.write_bytes(text.encode("latin-1"))

    patch = Path(r"C:\xampp\htdocs\patch\System\iteminfo_sak.lub")
    if patch.parent.exists():
        patch.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ITEMINFO, patch)

    # verify no empty among db items
    blocks2 = parse_iteminfo(text)
    still = [
        iid
        for iid, b in blocks2.items()
        if iid in db and (b["idRes"] == "" or b["udRes"] == "")
    ]

    lines = [
        f"backup={bak}",
        f"empty_before={len(empty)}",
        f"applied={len(applied)}",
        f"still_empty_in_db={len(still)}",
        "",
        "=== APPLIED (id <- donor, type, subtype) ===",
    ]
    for row in sorted(applied):
        lines.append(f"{row[0]}\t<- {row[1]}\t{row[2]}\t{row[3]}")
    if still:
        lines.append("")
        lines.append("=== STILL EMPTY ===")
        for iid in still[:50]:
            lines.append(str(iid))
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"applied={len(applied)} still={len(still)} backup={bak.name}")


if __name__ == "__main__":
    main()
