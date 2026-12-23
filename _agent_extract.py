# -*- coding: utf-8 -*-
import re
from pathlib import Path

base = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
out = base / "_agent_work"
out.mkdir(exist_ok=True)

# --- item_db extract ---
text = (base / "db/import/item_db.yml").read_bytes().decode("utf-8-sig")
lines = text.splitlines()
results = []
summaries = []
for i in range(39172, 39189):
    pat = f"  - Id: {i}"
    start = None
    for n, l in enumerate(lines):
        if l == pat or l.strip() == f"- Id: {i}":
            start = n
            break
    if start is None:
        summaries.append(f"{i}|MISSING")
        continue
    end = start + 1
    while end < len(lines):
        l = lines[end]
        if re.match(r"^  - Id: \d+", l):
            break
        end += 1
    block = "\n".join(lines[start:end])
    results.append(block)
    def g(rx, default="-"):
        m = re.search(rx, block)
        return m.group(1).strip() if m else default
    summaries.append(
        "|".join([
            str(i),
            g(r"AegisName:\s*(\S+)"),
            g(r"Name:\s*(.+)"),
            g(r"Type:\s*(\S+)"),
            g(r"SubType:\s*(\S+)"),
            "Atk=" + g(r"Attack:\s*(\S+)"),
            "Matk=" + g(r"MagicAttack:\s*(\S+)"),
            "View=" + g(r"View:\s*(\S+)"),
            "Slots=" + g(r"Slots:\s*(\S+)"),
            "WLv=" + g(r"WeaponLevel:\s*(\S+)"),
        ])
    )

(out / "items_39172_39188.yml").write_text("\n".join(results), encoding="utf-8")
(out / "items_summary.txt").write_text("\n".join(summaries), encoding="utf-8")

# --- iteminfo extract ---
ii_path = Path(r"C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub")
ii = ii_path.read_bytes().decode("latin-1")

def extract_entry(iid):
    m = re.search(r"\[" + str(iid) + r"\]\s*=\s*\{", ii)
    if not m:
        return None
    i = m.end() - 1
    depth = 0
    for j in range(i, len(ii)):
        c = ii[j]
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                end = j + 1
                if end < len(ii) and ii[end] == ",":
                    end += 1
                return ii[m.start():end]
    return None

for iid in (39171, 39188):
    e = extract_entry(iid)
    if e:
        (out / f"ii_{iid}.txt").write_bytes(e.encode("latin-1"))

# official weapon refs
refs = {
    "huuma": [13300, 13301, 13302, 13303, 13304, 13305, 13307],
    "revolver": [13100, 13101, 13102, 13150, 13157, 13158],
    "book": [1550, 1551, 1552, 1571, 1572, 1574],
    "knuckle": [1820, 1821, 1822, 1825, 1826, 1827],
}
ref_lines = []
for kind, ids in refs.items():
    ref_lines.append("--- " + kind)
    for iid in ids:
        e = extract_entry(iid)
        if not e:
            ref_lines.append(f"  {iid}: MISSING")
            continue
        rn = re.search(r'identifiedResourceName\s*=\s*"([^"]*)"', e)
        cn = re.search(r"ClassNum\s*=\s*(\d+)", e)
        sc = re.search(r"slotCount\s*=\s*(\d+)", e)
        # keep resource as latin-1 repr hex for safety
        res = rn.group(1) if rn else "?"
        ref_lines.append(
            f"  {iid}: class={cn.group(1) if cn else '?'} slots={sc.group(1) if sc else '?'} res_hex={res.encode('latin-1').hex()}"
        )
        (out / f"ref_{iid}.txt").write_bytes(e.encode("latin-1"))

(out / "refs.txt").write_text("\n".join(ref_lines), encoding="utf-8")

# also dump recent 自創 / 技能修改 mentions
for name in ("自創.md", "技能修改.md", "record.md", "未完成任務.md"):
    p = base / name
    if not p.exists():
        continue
    t = p.read_text(encoding="utf-8", errors="replace")
    hits = []
    for line in t.splitlines():
        if any(x in line for x in ("39172", "39188", "驅魔", "EXORC", "四系專武", "風魔", "左輪")):
            hits.append(line)
    (out / f"hits_{name}").write_text("\n".join(hits[-80:]), encoding="utf-8")

(out / "done.txt").write_text("ok", encoding="utf-8")
print("done")
