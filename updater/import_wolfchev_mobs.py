# -*- coding: utf-8 -*-
"""Extract Bio4 Wolfchev mobs from RE mob_db into import/mob_db.yml"""
from pathlib import Path
import re

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
RE_MOB = ROOT / "db" / "re" / "mob_db.yml"
IMPORT_MOB = ROOT / "db" / "import" / "mob_db.yml"
NEED = list(range(2235, 2245))  # 2235-2244

text = RE_MOB.read_text(encoding="utf-8")
# Split by "  - Id:" entries
parts = re.split(r"(?=  - Id: \d+\n)", text)
entries = {}
for p in parts:
    m = re.match(r"  - Id: (\d+)\n", p)
    if not m:
        continue
    mid = int(m.group(1))
    if mid in NEED:
        # trim trailing blank lines for cleanliness but keep content until next would start
        entries[mid] = p.rstrip() + "\n"

missing = [i for i in NEED if i not in entries]
print("found", sorted(entries), "missing", missing)

imp = IMPORT_MOB.read_text(encoding="utf-8")
# ensure Body exists
if "Body:" not in imp:
    if not imp.endswith("\n"):
        imp += "\n"
    imp += "\nBody:\n"

# remove old auto block if present
imp = re.sub(
    r"\n# BEGIN AutoImport Wolfchev Bio4 Mobs.*?\# END AutoImport Wolfchev Bio4 Mobs\n?",
    "\n",
    imp,
    flags=re.S,
)

block = ["\n# BEGIN AutoImport Wolfchev Bio4 Mobs\n"]
for mid in NEED:
    block.append(entries[mid])
    if not entries[mid].endswith("\n"):
        block.append("\n")
block.append("# END AutoImport Wolfchev Bio4 Mobs\n")

if not imp.rstrip().endswith("Body:") and "Body:" in imp:
    # append after Body content
    out = imp.rstrip() + "\n" + "".join(block)
else:
    # Body empty
    out = imp.rstrip() + "\n" + "".join(block)

# Fix if Body: then immediately our entries without indent issue - entries already have 2-space indent
IMPORT_MOB.write_text(out, encoding="utf-8")
print("wrote", IMPORT_MOB, "bytes", IMPORT_MOB.stat().st_size)
