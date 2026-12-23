# -*- coding: utf-8 -*-
"""Verify RX comp NPC opt arrays match menu CSV (round-3 self-check)."""
import csv
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
PLAN = ROOT / "backup" / "rx_keep2_purge_plan_20261215"
npc = (ROOT / "npc" / "custom" / "RX補償選卡清除.txt").read_bytes()
text = npc.decode("cp950", errors="strict")

csv_map = defaultdict(set)
with (PLAN / "menu_options_per_account.csv").open(encoding="utf-8", newline="") as f:
    for r in csv.DictReader(f):
        csv_map[int(r["account_id"])].add(int(r["nameid"]))

m_aid = re.search(r"setarray \.opt_aid\[0\], ([^;]+);", text)
m_nid = re.search(r"setarray \.opt_nid\[0\], ([^;]+);", text)
aids = [int(x) for x in m_aid.group(1).split(",")]
nids = [int(x) for x in m_nid.group(1).split(",")]
npc_map = defaultdict(set)
for a, n in zip(aids, nids):
    npc_map[a].add(n)

err = []
for aid, s in csv_map.items():
    if s != npc_map.get(aid, set()):
        err.append((aid, sorted(s - npc_map.get(aid, set())), sorted(npc_map.get(aid, set()) - s)))
for aid in npc_map:
    if aid not in csv_map:
        err.append((aid, "extra_in_npc", sorted(npc_map[aid])))

print("OK" if not err else "MISMATCH")
for e in err:
    print(e)
print("npc_opts", len(aids), "csv_rows", sum(len(v) for v in csv_map.values()))