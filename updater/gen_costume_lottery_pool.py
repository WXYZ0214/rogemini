# -*- coding: utf-8 -*-
"""從 服飾_可用ID名稱清單.md 產生 npc/custom/服飾抽獎_獎池.txt"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MD = ROOT / "服飾_可用ID名稱清單.md"
OUT = ROOT / "npc" / "custom" / "服飾抽獎_獎池.txt"
CHUNK = 100


def main() -> int:
    text = MD.read_text(encoding="utf-8")
    ids = [int(m.group(1)) for m in re.finditer(r"(?m)^\| (\d+) \|", text)]
    if not ids:
        print("no ids found", file=__import__("sys").stderr)
        return 1

    lines: list[str] = []
    lines.append("// 自動產生自 服飾_可用ID名稱清單.md — 請跑 updater/gen_costume_lottery_pool.py")
    lines.append("-	script	#CostumeLotteryPool	-1,{")
    lines.append("OnInit:")
    lines.append("	.size = 0;")
    for i in range(0, len(ids), CHUNK):
        part = ids[i : i + CHUNK]
        arr = ",".join(str(x) for x in part)
        lines.append(f"	setarray .@b[0],{arr};")
        lines.append(f"	copyarray .pool[.size], .@b[0], {len(part)};")
        lines.append(f"	.size += {len(part)};")
    lines.append('	debugmes "[CostumeLottery] pool size=" + .size;')
    lines.append("	end;")
    lines.append("}")
    lines.append("")
    lines.append("function	script	F_CostumeLotterySize	{")
    lines.append('	return getvariableofnpc(.size, "#CostumeLotteryPool");')
    lines.append("}")
    lines.append("")
    lines.append("function	script	F_CostumeLotteryGet	{")
    lines.append("	.@i = getarg(0);")
    lines.append('	.@sz = getvariableofnpc(.size, "#CostumeLotteryPool");')
    lines.append("	if (.@i < 0 || .@i >= .@sz) return 0;")
    lines.append('	return getvariableofnpc(.pool[.@i], "#CostumeLotteryPool");')
    lines.append("}")
    lines.append("")
    lines.append("function	script	F_CostumeLotteryHas	{")
    lines.append("	.@id = getarg(0);")
    lines.append('	.@sz = getvariableofnpc(.size, "#CostumeLotteryPool");')
    lines.append("	for (.@i = 0; .@i < .@sz; .@i++) {")
    lines.append('		if (getvariableofnpc(.pool[.@i], "#CostumeLotteryPool") == .@id)')
    lines.append("			return 1;")
    lines.append("	}")
    lines.append("	return 0;")
    lines.append("}")
    lines.append("")

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {OUT} count={len(ids)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
