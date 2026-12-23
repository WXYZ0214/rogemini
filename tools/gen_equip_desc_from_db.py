# -*- coding: utf-8 -*-
"""
依本服套用 item_db（pre-re + import）為裝備產生對齊功能的說明預覽。
預設只寫預覽，不改 iteminfo。加 --apply 才寫入（需再人工確認）。
"""
from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import yaml

ROOT = Path(r"C:\Users\adi\Desktop\Pandas-1.2.4")
OUT = ROOT / "tools" / "_itemdb_diff_out"
CLIENT_ITEMINFO = Path(r"C:\Users\adi\Desktop") / "自由仙境" / "System" / "iteminfo_sak.lub"

EQUIP_TYPES = {"Weapon", "Armor", "Shadowgear", "Ammo", "Petarmor"}

BONUS_ZH = {
    "bStr": "STR",
    "bAgi": "AGI",
    "bVit": "VIT",
    "bInt": "INT",
    "bDex": "DEX",
    "bLuk": "LUK",
    "bAllStats": "全能力",
    "bMaxHP": "MaxHP",
    "bMaxSP": "MaxSP",
    "bMaxHPrate": "MaxHP%",
    "bMaxSPrate": "MaxSP%",
    "bBaseAtk": "物理攻擊",
    "bAtk": "物理攻擊",
    "bAtkRate": "物理攻擊%",
    "bMatk": "魔法攻擊",
    "bMatkRate": "魔法攻擊%",
    "bDef": "防禦",
    "bDef2": "防禦",
    "bMdef": "魔法防禦",
    "bMdef2": "魔法防禦",
    "bHit": "命中",
    "bFlee": "迴避",
    "bFlee2": "完全迴避",
    "bCritical": "暴擊",
    "bCritAtkRate": "暴擊傷害%",
    "bAspd": "攻擊速度",
    "bAspdRate": "攻擊速度%",
    "bCastrate": "變詠%",
    "bUseSPrate": "SP 消耗%",
    "bHPrecovRate": "HP 自然恢復%",
    "bSPrecovRate": "SP 自然恢復%",
    "bHealPower": "治癒量%",
    "bAddItemHealRate": "道具恢復量%",
    "bSpeedRate": "移動速度%",
    "bLongAtkRate": "遠距傷害%",
    "bShortAtkRate": "近戰傷害%",
    "bCritDefRate": "暴擊抗性%",
    "bNearAtkDef": "近戰減傷%",
    "bLongAtkDef": "遠距減傷%",
    "bMagicAtkDef": "魔法減傷%",
    "bPerfectHitAddRate": "完全命中%",
    "bUnbreakableWeapon": "武器不會損壞",
    "bUnbreakableArmor": "防具不會損壞",
    "bBreakWeaponRate": "破壞武器%",
    "bBreakArmorRate": "破壞防具%",
    "bAddMonsterDropItem": "掉落道具機率",
    "bIgnoreDefRace": "無視體防種族",
    "bIgnoreMdefRace": "無視魔防種族",
    "bAtkEle": "攻擊屬性",
    "bDefEle": "防禦屬性",
}


def read_yaml_text(p: Path) -> str:
    raw = p.read_bytes()
    if raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("utf-8", errors="replace")
    return "".join(
        ch if (ch in "\n\t\r" or (ord(ch) >= 32 and not (0x7F <= ord(ch) <= 0x9F))) else "?"
        for ch in text
    )


def load_body(paths: list[Path]) -> dict[int, dict]:
    items: dict[int, dict] = {}
    for p in paths:
        if not p.exists():
            continue
        data = yaml.safe_load(read_yaml_text(p))
        for it in data.get("Body") or []:
            if isinstance(it, dict) and "Id" in it:
                items[int(it["Id"])] = it
    return items


def load_applied() -> dict[int, dict]:
    pre = load_body(
        [
            ROOT / "db/pre-re/item_db_usable.yml",
            ROOT / "db/pre-re/item_db_equip.yml",
            ROOT / "db/pre-re/item_db_etc.yml",
        ]
    )
    imp = load_body([ROOT / "db/import/item_db.yml"])
    pre.update(imp)
    return pre


def jobs_text(it: dict) -> str:
    jobs = it.get("Jobs") or {}
    if not jobs or jobs.get("All"):
        return "全職業"
    names = sorted(k for k, v in jobs.items() if v and k != "All")
    return "/".join(names) if names else "全職業"


def locs_text(it: dict) -> str:
    loc = it.get("Locations") or {}
    names = sorted(k for k, v in loc.items() if v)
    return "/".join(names) if names else ""


def script_lines(script: str | None) -> list[str]:
    if not script:
        return []
    s = str(script).replace("\r", "")
    lines: list[str] = []
    # simple bonus X, n;
    for m in re.finditer(
        r"bonus2?\s+(b[A-Za-z0-9_]+)\s*,\s*([^;]+);", s
    ):
        key, args = m.group(1), m.group(2).strip()
        zh = BONUS_ZH.get(key, key)
        if key in ("bUnbreakableWeapon", "bUnbreakableArmor") and args in ("0", "1", "true", "True"):
            lines.append(f"{zh}")
        else:
            lines.append(f"{zh} +{args}" if re.fullmatch(r"-?\d+", args) and not args.startswith("-") else f"{zh} {args}")
    # skill / autospell rough
    for m in re.finditer(r"skill\s+\"?([A-Za-z0-9_]+)\"?\s*,\s*(\d+)", s):
        lines.append(f"賦予技能 {m.group(1)} Lv.{m.group(2)}")
    for m in re.finditer(r"bonus3\s+bAutoSpell(?:WhenHit)?\s*,\s*\"?([A-Za-z0-9_]+)\"?\s*,\s*(\d+)\s*,\s*(\d+)", s):
        lines.append(f"自動施放 {m.group(1)} Lv.{m.group(2)}（{m.group(3)}/10%）")
    # refine blocks: keep short note
    if "getrefine()" in s:
        lines.append("（含精煉相關效果，以伺服器為準）")
    # if nothing parsed but script exists
    if not lines and s.strip():
        compact = re.sub(r"\s+", " ", s.strip())
        lines.append(f"特殊效果：{compact[:120]}{'…' if len(compact)>120 else ''}")
    # dedupe keep order
    seen = set()
    out = []
    for x in lines:
        if x not in seen:
            seen.add(x)
            out.append(x)
    return out


def build_desc(it: dict) -> list[str]:
    """功能對齊用說明行（繁中）。"""
    name = it.get("Name") or it.get("AegisName") or str(it.get("Id"))
    lines = [f"^FF8800{name}^000000"]
    t = it.get("Type") or ""
    st = it.get("SubType")
    if t == "Weapon":
        lines.append(f"類型: ^777777武器{(' / '+str(st)) if st else ''}^000000")
        if it.get("Attack") is not None:
            lines.append(f"攻擊: ^777777{it['Attack']}^000000")
        if it.get("MagicAttack"):
            lines.append(f"魔法攻擊: ^777777{it['MagicAttack']}^000000")
        if it.get("Range") is not None:
            lines.append(f"攻擊距離: ^777777{it['Range']}^000000")
        if it.get("WeaponLevel") is not None:
            lines.append(f"武器等級: ^777777{it['WeaponLevel']}^000000")
    elif t == "Armor":
        lines.append("類型: ^777777防具^000000")
        loc = locs_text(it)
        if loc:
            lines.append(f"裝備位置: ^777777{loc}^000000")
        if it.get("Defense") is not None:
            lines.append(f"防禦: ^777777{it['Defense']}^000000")
        if it.get("ArmorLevel") is not None:
            lines.append(f"防具等級: ^777777{it['ArmorLevel']}^000000")
    else:
        lines.append(f"類型: ^777777{t}{(' / '+str(st)) if st else ''}^000000")
        if it.get("Attack") is not None:
            lines.append(f"攻擊: ^777777{it['Attack']}^000000")
        if it.get("Defense") is not None:
            lines.append(f"防禦: ^777777{it['Defense']}^000000")

    if it.get("Weight") is not None:
        # Weight in DB is *10
        w = it["Weight"]
        lines.append(f"重量: ^777777{w/10:g}^000000")
    if it.get("EquipLevelMin") is not None:
        lines.append(f"需求等級: ^777777{it['EquipLevelMin']}^000000")
    if it.get("Slots"):
        lines.append(f"插槽: ^777777{it['Slots']}^000000")
    lines.append(f"職業: ^777777{jobs_text(it)}^000000")
    if it.get("Refineable") is False:
        lines.append("^777777不可精煉^000000")

    for src_key, title in (("Script", "裝備效果"), ("EquipScript", "穿戴效果"), ("UnEquipScript", "卸下效果")):
        eff = script_lines(it.get(src_key))
        if eff:
            lines.append(f"^0055FF{title}^000000")
            lines.extend(eff)

    lines.append("^0000FF本說明依伺服器 Pre-Re 數值自動產生^000000")
    return lines


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只處理前 N 筆裝備（預覽用）")
    ap.add_argument("--ids", type=str, default="", help="逗號分隔指定 ID")
    args = ap.parse_args()

    applied = load_applied()
    equips = {
        i: it
        for i, it in applied.items()
        if (it.get("Type") in EQUIP_TYPES)
        or it.get("Locations")
        or it.get("Attack") is not None
        or it.get("Defense") is not None
    }
    # prefer Type filter; Locations catch hats without Type quirks
    equips = {
        i: it
        for i, it in applied.items()
        if it.get("Type") in EQUIP_TYPES
    }

    if args.ids:
        want = {int(x) for x in args.ids.split(",") if x.strip()}
        equips = {i: equips[i] for i in want if i in equips}

    ids = sorted(equips)
    if args.limit:
        ids = ids[: args.limit]

    OUT.mkdir(parents=True, exist_ok=True)
    preview_csv = OUT / "equip_desc_from_db_preview.csv"
    preview_md = OUT / "equip_desc_from_db_preview.md"

    rows = []
    md_lines = [
        "# 裝備說明預覽（依本服 Pre-Re＋import 自動產生）",
        "",
        f"共 {len(ids)} 筆。確認格式後再決定是否寫入 iteminfo。",
        "",
    ]

    for iid in ids:
        it = equips[iid]
        desc = build_desc(it)
        rows.append(
            {
                "Id": iid,
                "AegisName": it.get("AegisName"),
                "Name": it.get("Name"),
                "Type": it.get("Type"),
                "DescLines": " || ".join(desc),
            }
        )
        if len(md_lines) < 200:  # 前若干筆寫進 md
            md_lines.append(f"## {iid} {it.get('Name')}")
            md_lines.append("")
            for line in desc:
                md_lines.append(f"- {line}")
            md_lines.append("")

    with preview_csv.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["Id", "AegisName", "Name", "Type", "DescLines"])
        w.writeheader()
        w.writerows(rows)

    preview_md.write_text("\n".join(md_lines), encoding="utf-8")
    print(f"equips: {len(ids)}")
    print(f"wrote {preview_csv}")
    print(f"wrote {preview_md}")


if __name__ == "__main__":
    main()
