# -*- coding: utf-8 -*-
"""
Fix empty identifiedResourceName / unidentifiedResourceName in iteminfo_sak.lub
by copying from high-confidence sibling items. Latin-1 1:1 byte-safe.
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
REPORT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4\updater\_empty_res_fixed.txt")

# Known manual overrides (empty id -> donor id)
MANUAL = {
    1177: 1164,  # Muramash -> Muramasa
}

SHORT_STEMS = {
    "Bow", "Staff", "Mace", "Katar", "Spear", "Book", "Sword", "Axe",
    "Knife", "Dagger", "Fist", "Guitar", "Whip", "Rod", "Lance", "Pike",
}


def parse_iteminfo(text):
    blocks = {}
    positions = []  # (iid, start, end) last occurrence order for rewrite
    matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", text))
    for i, m in enumerate(matches):
        iid = int(m.group(1))
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        # trim to this block only (don't swallow next)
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
        positions.append(iid)
    return blocks, positions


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
            aegis = re.search(r"AegisName: (\S+)", block)
            name = re.search(r"Name: (.+)", block)
            view = re.search(r"View: (\d+)", block)
            subtype = re.search(r"SubType: (\S+)", block)
            itype = re.search(r"Type: (\S+)", block)
            db[iid] = {
                "aegis": aegis.group(1) if aegis else "",
                "name": name.group(1).strip() if name else "",
                "view": int(view.group(1)) if view else None,
                "subtype": subtype.group(1) if subtype else "",
                "type": itype.group(1) if itype else "",
            }
    return db


def aegis_bases(aegis: str):
    """Generate candidate base AegisNames from a variant name."""
    out = []
    a = aegis
    for suf in ("_C", "_M", "_I", "__", "_"):
        if a.endswith(suf):
            out.append(a[: -len(suf)])
    # F_ / E_ festival prefixes
    if a.startswith("F_") or a.startswith("E_"):
        rest = a[2:]
        out.append(rest)
        for suf in ("_C", "_M", "_I", "__", "_"):
            if rest.endswith(suf):
                out.append(rest[: -len(suf)])
    # unique preserve order
    seen = set()
    res = []
    for x in out:
        if x and x not in seen:
            seen.add(x)
            res.append(x)
    return res


def find_donor(iid, db, blocks, aegis_good):
    if iid in MANUAL:
        d = MANUAL[iid]
        if d in blocks and blocks[d]["idRes"]:
            return d, "manual"

    info = db.get(iid)
    if not info:
        return None, "not_in_db"
    a = info["aegis"]

    for base in aegis_bases(a):
        # Exact base after stripping _C/_M/... is safe even for short stems like Pike/Fist
        if base in aegis_good:
            return aegis_good[base], f"aegis_base:{base}"
        # also try base_ / base__ if those are the "good" slot versions
        for alt in (base + "_", base + "__"):
            if alt in aegis_good:
                return aegis_good[alt], f"aegis_alt:{alt}"

    # Same display Name + same SubType
    if info["name"] and info["subtype"]:
        for oid, o in db.items():
            if oid == iid:
                continue
            if o["name"] == info["name"] and o["subtype"] == info["subtype"]:
                if oid in blocks and blocks[oid]["idRes"]:
                    return oid, f"same_name_subtype:{info['name']}"

    # View as item id only if same type/subtype and View >= 500 (avoid apple/etc)
    v = info["view"]
    if v and v >= 500 and v in blocks and blocks[v]["idRes"]:
        vo = db.get(v)
        if vo and (not info["subtype"] or vo.get("subtype") == info["subtype"]):
            return v, f"view:{v}"

    return None, "no_safe_donor"


def apply_fix(text, blocks, iid, donor_id):
    """Replace empty resource strings in the LAST occurrence block of iid."""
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

    def repl_field(block_s, field, new_val):
        nonlocal changed
        pat = re.compile(rf'({field}\s*=\s*")([^"]*)(")')
        m = pat.search(block_s)
        if not m:
            return block_s
        if m.group(2) == new_val:
            return block_s
        changed = True
        return pat.sub(rf'\1{new_val}\3', block_s, count=1)

    # Only fill if empty
    if b["idRes"] == "" or b["idRes"] is None:
        if b["has_id"]:
            new_block = repl_field(new_block, "identifiedResourceName", id_res)
    if b["udRes"] == "" or b["udRes"] is None:
        if b["has_ud"]:
            new_block = repl_field(new_block, "unidentifiedResourceName", ud_res)

    if not changed:
        return text, False
    return text[:start] + new_block + text[end:], True


def main():
    raw = ITEMINFO.read_bytes()
    text = raw.decode("latin-1")
    blocks, _ = parse_iteminfo(text)
    db = parse_db()

    aegis_good = {}
    for iid, b in blocks.items():
        if b["idRes"] and iid in db and db[iid]["aegis"]:
            aegis_good[db[iid]["aegis"]] = iid

    empty_ids = [
        iid
        for iid, b in sorted(blocks.items())
        if (b["idRes"] in (None, "") or b["udRes"] in (None, "")) and iid in db
    ]

    fixes = []
    skipped = []
    for iid in empty_ids:
        donor, reason = find_donor(iid, db, blocks, aegis_good)
        if donor:
            fixes.append((iid, donor, reason, db[iid]["aegis"], db[iid]["name"]))
        else:
            skipped.append((iid, reason, db[iid]["aegis"], db[iid]["name"]))

    # Backup
    bak = ITEMINFO.with_name(
        ITEMINFO.name + f".backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    )
    shutil.copy2(ITEMINFO, bak)

    applied = []
    # Apply from high id to low so earlier start offsets remain valid? 
    # Actually we rewrite full text sequentially from end to start.
    fixes_sorted = sorted(fixes, key=lambda x: blocks[x[0]]["start"], reverse=True)
    for iid, donor, reason, aegis, name in fixes_sorted:
        text2, ok = apply_fix(text, blocks, iid, donor)
        if ok:
            text = text2
            # refresh this block's end lengths by re-parse is heavy;
            # since we go reverse by start, and only modify inside block
            # without changing block boundaries length... wait, filling empty
            # "" with longer string DOES change length and shifts later starts.
            # Going reverse (high start first) keeps earlier starts valid.
            applied.append((iid, donor, reason, aegis, name))
            # Update blocks[iid] end for consistency not needed if reverse

    ITEMINFO.write_bytes(text.encode("latin-1"))

    # Also copy to patch if exists
    patch = Path(r"C:\xampp\htdocs\patch\System\iteminfo_sak.lub")
    if patch.parent.exists():
        patch.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ITEMINFO, patch)

    lines = [
        f"backup={bak}",
        f"empty_in_db={len(empty_ids)}",
        f"fixable={len(fixes)}",
        f"applied={len(applied)}",
        f"skipped={len(skipped)}",
        "",
        "=== APPLIED ===",
    ]
    for row in sorted(applied):
        lines.append(f"{row[0]}\t<- {row[1]}\t{row[2]}\t{row[3]}\t{row[4]}")
    lines.append("")
    lines.append("=== SKIPPED ===")
    for row in skipped:
        lines.append(f"{row[0]}\t{row[1]}\t{row[2]}\t{row[3]}")
    REPORT.write_text("\n".join(lines), encoding="utf-8")
    print(f"applied={len(applied)} skipped={len(skipped)} backup={bak.name}")
    print(f"report={REPORT}")


if __name__ == "__main__":
    main()
