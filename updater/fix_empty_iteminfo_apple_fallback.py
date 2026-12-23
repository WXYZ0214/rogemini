# -*- coding: utf-8 -*-
"""Fill ALL remaining empty resource names (even not in server db) with apple sprite."""
import re
import shutil
from datetime import datetime
from pathlib import Path

ITEMINFO = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub")
APPLE = 512

text = ITEMINFO.read_bytes().decode("latin-1")
matches = list(re.finditer(r"\[(\d+)\]\s*=\s*\{", text))
blocks = {}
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

# get apple resource
b512 = blocks[APPLE]
apple = b512["idRes"]
assert apple, "apple resource missing"

empty = [i for i, b in blocks.items() if b["idRes"] == "" or b["udRes"] == ""]
print("empty_all", len(empty))
if not empty:
    print("nothing to do")
    raise SystemExit(0)

bak = ITEMINFO.with_name(ITEMINFO.name + f".backup_apple_{datetime.now().strftime('%Y%m%d_%H%M%S')}")
shutil.copy2(ITEMINFO, bak)

n = 0
for iid in sorted(empty, key=lambda x: blocks[x]["start"], reverse=True):
    b = blocks[iid]
    start, end = b["start"], b["end"]
    block = text[start:end]
    new_block = block
    if b["has_id"] and b["idRes"] == "":
        new_block = re.sub(
            r'(identifiedResourceName\s*=\s*")([^"]*)(")',
            rf"\1{apple}\3",
            new_block,
            count=1,
        )
    if b["has_ud"] and b["udRes"] == "":
        new_block = re.sub(
            r'(unidentifiedResourceName\s*=\s*")([^"]*)(")',
            rf"\1{apple}\3",
            new_block,
            count=1,
        )
    if new_block != block:
        text = text[:start] + new_block + text[end:]
        n += 1

ITEMINFO.write_bytes(text.encode("latin-1"))
patch = Path(r"C:\xampp\htdocs\patch\System\iteminfo_sak.lub")
if patch.parent.exists():
    shutil.copy2(ITEMINFO, patch)

# recount
text2 = ITEMINFO.read_bytes().decode("latin-1")
still = 0
for m in re.finditer(r'identifiedResourceName\s*=\s*""', text2):
    still += 1
print("filled", n, "still_empty_idRes_quotes", still, "bak", bak.name)
