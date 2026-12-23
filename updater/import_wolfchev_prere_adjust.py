# -*- coding: utf-8 -*-
from pathlib import Path
import re

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
NEED = [15044, 13069, 13070, 1392, 1393]  # 二轉可用獎勵
sources = [
    ROOT / "db" / "re" / "item_db_equip.yml",
    ROOT / "db" / "re" / "item_db_etc.yml",
    ROOT / "db" / "re" / "item_db_usable.yml",
]
# skip if already in pre-re equip/etc
pre_texts = []
for p in (ROOT / "db" / "pre-re").glob("item_db*.yml"):
    pre_texts.append(p.read_text(encoding="utf-8", errors="replace"))
pre_all = "\n".join(pre_texts)
imp_path = ROOT / "db" / "import" / "item_db.yml"
imp = imp_path.read_text(encoding="utf-8")

need2 = [i for i in NEED if f"- Id: {i}" not in pre_all and f"- Id: {i}" not in imp]
print("to import", need2)

entries = {}
for src in sources:
    text = src.read_text(encoding="utf-8")
    parts = re.split(r"(?=  - Id: \d+\n)", text)
    for p in parts:
        m = re.match(r"  - Id: (\d+)\n", p)
        if not m:
            continue
        iid = int(m.group(1))
        if iid in need2 and iid not in entries:
            entries[iid] = p.rstrip() + "\n"

imp = re.sub(
    r"\n# BEGIN AutoImport Wolfchev PreRE2nd Items.*?\# END AutoImport Wolfchev PreRE2nd Items\n?",
    "\n",
    imp,
    flags=re.S,
)
if entries:
    block = ["\n# BEGIN AutoImport Wolfchev PreRE2nd Items\n"]
    for iid in sorted(entries):
        block.append(entries[iid])
    block.append("# END AutoImport Wolfchev PreRE2nd Items\n")
    imp_path.write_text(imp.rstrip() + "\n" + "".join(block), encoding="utf-8")
    print("wrote items", sorted(entries))
else:
    print("no new items")

# quest targets for Bio3 only
qpath = ROOT / "db" / "import" / "quest_db.yml"
qt = qpath.read_text(encoding="utf-8")
qt = re.sub(
    r"\n# BEGIN AutoImport Wolfchev Bio3 Quests.*?\# END AutoImport Wolfchev Bio3 Quests\n?",
    "\n",
    qt,
    flags=re.S,
)
if "Body:" not in qt:
    qt = qt.rstrip() + "\n\nBody:\n"
qblock = """
# BEGIN AutoImport Wolfchev Bio3 Quests
  - Id: 5113
    Title: "[休息] 大騎士"
    Targets:
      - Mob: B_SEYREN
        Count: 1
  - Id: 5115
    Title: "[休息] 神官"
    Targets:
      - Mob: B_MAGALETA
        Count: 1
  - Id: 5117
    Title: "[休息] 超魔導士"
    Targets:
      - Mob: B_KATRINN
        Count: 1
  - Id: 5119
    Title: "[休息] 神工匠"
    Targets:
      - Mob: B_HARWORD
        Count: 1
  - Id: 5121
    Title: "[休息] 十字刺客"
    Targets:
      - Mob: B_EREMES
        Count: 1
  - Id: 5123
    Title: "[休息] 神射手"
    Targets:
      - Mob: B_SHECIL
        Count: 1
# END AutoImport Wolfchev Bio3 Quests
"""
qpath.write_text(qt.rstrip() + "\n" + qblock, encoding="utf-8")
print("quest_db updated")
