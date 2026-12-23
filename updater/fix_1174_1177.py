# -*- coding: utf-8 -*-
"""Fix 1174/1177 in iteminfo_sak.lub and iteminfo_sak2.lub (resources + ClassNum)."""
import re
import shutil
from datetime import datetime
from pathlib import Path

SAK = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub")
SAK2 = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak2.lub")


def get_block(text, iid):
    idxs = [m.start() for m in re.finditer(rf"\[{iid}\]\s*=\s*\{{", text)]
    if not idxs:
        return None, None, None
    s = idxs[-1]
    nxt = re.search(r"\n\[\d+\]\s*=\s*\{", text[s + 1 : s + 8000])
    e = s + 1 + nxt.start() if nxt else min(len(text), s + 4000)
    return s, e, text[s:e]


def field(block, name):
    m = re.search(rf'{name}\s*=\s*"([^"]*)"', block)
    return m.group(1) if m else None


def set_field_str(block, name, value):
    pat = re.compile(rf'({name}\s*=\s*")([^"]*)(")')
    if pat.search(block):
        return pat.sub(rf"\1{value}\3", block, count=1)
    return block


def set_classnum(block, value):
    pat = re.compile(r"(ClassNum\s*=\s*)(\d+)")
    if pat.search(block):
        return pat.sub(rf"\g<1>{value}", block, count=1)
    # insert before closing if missing
    if "ClassNum" not in block:
        block = re.sub(r"(\n\})", rf"\nClassNum = {value}\1", block, count=1)
    return block


def fix_file(path: Path, fixes: dict):
    """fixes: iid -> (donor_iid, classnum)"""
    if not path.exists():
        print(path.name, "missing")
        return
    bak = path.with_name(path.name + f".backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
    shutil.copy2(path, bak)
    text = path.read_bytes().decode("latin-1")

    # apply high start first
    jobs = []
    for iid, (donor, cnum) in fixes.items():
        ds, de, dblock = get_block(text, donor)
        if dblock is None:
            print(path.name, "donor missing", donor)
            continue
        id_res = field(dblock, "identifiedResourceName")
        ud_res = field(dblock, "unidentifiedResourceName") or id_res
        if not id_res:
            print(path.name, "donor empty res", donor)
            continue
        s, e, block = get_block(text, iid)
        if block is None:
            print(path.name, "target missing", iid)
            continue
        jobs.append((s, e, iid, id_res, ud_res, cnum))

    jobs.sort(key=lambda x: x[0], reverse=True)
    for s, e, iid, id_res, ud_res, cnum in jobs:
        block = text[s:e]
        block = set_field_str(block, "identifiedResourceName", id_res)
        block = set_field_str(block, "unidentifiedResourceName", ud_res)
        block = set_classnum(block, cnum)
        text = text[:s] + block + text[e:]
        print(path.name, "fixed", iid, "ClassNum", cnum, "res_len", len(id_res))

    path.write_bytes(text.encode("latin-1"))
    print("backup", bak.name)


# 1174 Executioner_C <- 1169 Executioner_ ClassNum 3
# 1177 Muramash <- 1164 Muramasa ClassNum 3 (or 49 from second occ - use 3 for 2hSword view)
fixes = {
    1174: (1169, 3),
    1177: (1164, 3),
}

fix_file(SAK, fixes)
fix_file(SAK2, fixes)

# sync patch
patch_dir = Path(r"C:\xampp\htdocs\patch\System")
if patch_dir.exists():
    shutil.copy2(SAK, patch_dir / "iteminfo_sak.lub")
    if SAK2.exists():
        shutil.copy2(SAK2, patch_dir / "iteminfo_sak2.lub")
    print("patched")

# verify
for path in (SAK, SAK2):
    t = path.read_bytes().decode("latin-1")
    for iid in (1174, 1177):
        s, e, b = get_block(t, iid)
        print(
            path.name,
            iid,
            "idRes",
            len(field(b, "identifiedResourceName") or ""),
            "ClassNum",
            re.search(r"ClassNum\s*=\s*(\d+)", b).group(1),
        )
