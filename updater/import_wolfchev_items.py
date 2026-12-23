# -*- coding: utf-8 -*-
"""Extract Wolfchev reward items from RE into import/item_db.yml"""
from pathlib import Path
import re

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
NEED = [6469, 6470, 6471, 16017, 18570]
# also ensure 2582 if only in re - check later
sources = [
    ROOT / "db" / "re" / "item_db_equip.yml",
    ROOT / "db" / "re" / "item_db_etc.yml",
    ROOT / "db" / "re" / "item_db_usable.yml",
]
entries = {}
for src in sources:
    text = src.read_text(encoding="utf-8")
    parts = re.split(r"(?=  - Id: \d+\n)", text)
    for p in parts:
        m = re.match(r"  - Id: (\d+)\n", p)
        if not m:
            continue
        iid = int(m.group(1))
        if iid in NEED and iid not in entries:
            entries[iid] = p.rstrip() + "\n"

print("found", sorted(entries))
missing = [i for i in NEED if i not in entries]
print("missing", missing)

imp_path = ROOT / "db" / "import" / "item_db.yml"
imp = imp_path.read_text(encoding="utf-8")
# strip BOM issues - keep as-is
imp = re.sub(
    r"\n# BEGIN AutoImport Wolfchev Bio4 Items.*?\# END AutoImport Wolfchev Bio4 Items\n?",
    "\n",
    imp,
    flags=re.S,
)
block = ["\n# BEGIN AutoImport Wolfchev Bio4 Items\n"]
for iid in NEED:
    block.append(entries[iid])
block.append("# END AutoImport Wolfchev Bio4 Items\n")
imp_path.write_text(imp.rstrip() + "\n" + "".join(block), encoding="utf-8")
print("appended to", imp_path)
