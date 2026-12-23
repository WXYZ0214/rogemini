# -*- coding: utf-8 -*-
"""Generate db/import/mob_db_boss_mvp_scale.yml from pre-re + import mob_db.

Rules (2026-09-17 主人調整):
  MVP / Boss 一律：Hp = 原版 ×2；戰鬥強度 = 原版 ×1.3
  若位於 import 空野外／空圖補怪 R 段（且非自創龍 31015／31016）：
    上述結果再 ×0.8（等同 R Boss 也吃弱化）
  MVP 判定：Modes.Mvp 或 MvpExp>0（同時是 Boss 只套一次，不疊加）
  Boss 判定：Class:Boss 且非 MVP

戰鬥強度欄位：Attack、Attack2、Defense、MagicDefense
（Pre-Re 無 Hit／Flee 欄；不動 Str～Luk／Exp／掉落）
Defense／MagicDefense 乘完後 clamp 到 Pre-Re signed char [-128, 127]

2026-10-09 主人：Boss／MVP Hp 再 ×1.3（HP_BOOST），GvG／寶箱／極低 HP 物件／木樁不套（HP_BOOST_SKIP）。
注意：當天 import 與本腳本已有落差（重跑會少 2156／2202／2208／2441／2442、多 31047），
yml 是直接改 Hp 行，未重跑本腳本；重跑前請先比對。
"""
from __future__ import annotations

import csv
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
PRE = ROOT / "db" / "pre-re" / "mob_db.yml"
IMP = ROOT / "db" / "import" / "mob_db.yml"
OUT_YML = ROOT / "db" / "import" / "mob_db_boss_mvp_scale.yml"
OUT_CSV = ROOT / "db" / "import" / "mob_db_boss_mvp_scale_baseline.csv"

HP_MULT = 2.0
INTENSITY_MULT = 1.3
R_BOSS_EXTRA = 0.8  # R 段 Boss／MVP 再乘
DEF_MIN, DEF_MAX = -128, 127
SKIP_CUSTOM = {31015, 31016}
HP_BOOST = 1.3
HP_BOOST_SKIP = {
    1288, 1905, 1907, 1908,  # GvG
    1902, 1903, 2288,  # 寶箱
    1395, 1396, 1397, 1398, 1877, 1951, 1952, 1953, 1954,  # 水晶 Hp 30
    1852, 1853, 1973, 2057, 20600, 1846,  # 極低 HP 物件
    2411,  # 木樁 DUMMY_150
}

MARK_YF = "# === 空野外刷怪 R-only"
MARK_RE = "# === 空圖補怪 RE-only"
MARK_END = "# === END 空圖補怪 RE-only ==="

INTENSITY_FIELDS = ("Attack", "Attack2", "Defense", "MagicDefense")

_ID_RE = re.compile(r"^  - Id:\s*(\d+)\s*$")
_LEVEL_RE = re.compile(r"^    Level:", re.M)
_CLASS_BOSS_RE = re.compile(r"^    Class:\s*Boss\s*$", re.M)
_MVP_MODE_RE = re.compile(r"^      Mvp:\s*[Tt]rue\s*$", re.M)
_MVP_EXP_RE = re.compile(r"^    MvpExp:\s*(\d+)\s*$", re.M)


def load_mobs(path: Path) -> dict[int, dict]:
    text = path.read_text(encoding="utf-8-sig")
    data = yaml.safe_load(text)
    body = data.get("Body") or []
    mobs: dict[int, dict] = {}
    for m in body:
        if isinstance(m, dict) and "Id" in m:
            mobs[int(m["Id"])] = m
    return mobs


def merge_modes(base, over) -> dict:
    modes = dict(base or {})
    modes.update(over or {})
    return modes


def scale_int(v, mult, *, is_def: bool = False, is_hp: bool = False):
    if v is None:
        return None
    n = int(round(float(v) * mult))
    if is_def:
        return max(DEF_MIN, min(DEF_MAX, n))
    if is_hp:
        return max(1, n)
    return max(0, n)


def collect_r_boss_mvp_ids(import_path: Path) -> set[int]:
    """空野外／空圖補怪段內、完整條目且為 Boss／MVP 的 Id（略過自創龍）。"""
    text = import_path.read_text(encoding="utf-8-sig")
    yf, re_s, re_e = text.find(MARK_YF), text.find(MARK_RE), text.find(MARK_END)
    if not (0 <= yf < re_s < re_e):
        return set()
    sec = text[yf : re_e + len(MARK_END)]
    ids: set[int] = set()
    cur_id: int | None = None
    cur: list[str] = []

    def flush() -> None:
        nonlocal cur_id, cur
        if cur_id is None:
            return
        if cur_id not in SKIP_CUSTOM:
            block = "\n".join(cur)
            if _LEVEL_RE.search(block):
                has_mvp = bool(_MVP_MODE_RE.search(block))
                m = _MVP_EXP_RE.search(block)
                mvp_exp = int(m.group(1)) if m else 0
                is_boss = bool(_CLASS_BOSS_RE.search(block))
                if has_mvp or mvp_exp > 0 or is_boss:
                    ids.add(cur_id)
        cur_id, cur = None, []

    for line in sec.splitlines():
        m = _ID_RE.match(line)
        if m:
            flush()
            cur_id = int(m.group(1))
            cur = [line]
        elif cur_id is not None:
            cur.append(line)
    flush()
    return ids


def main() -> None:
    mobs = load_mobs(PRE)
    for mid, m in load_mobs(IMP).items():
        if mid in mobs:
            base = dict(mobs[mid])
            modes = merge_modes(base.get("Modes"), m.get("Modes"))
            base.update(m)
            if modes:
                base["Modes"] = modes
            mobs[mid] = base
        else:
            mobs[mid] = m

    r_boss_ids = collect_r_boss_mvp_ids(IMP)

    rows = []
    for mid in sorted(mobs):
        m = mobs[mid]
        modes = m.get("Modes") or {}
        is_mvp = bool(modes.get("Mvp")) or int(m.get("MvpExp") or 0) > 0
        is_boss_class = m.get("Class") == "Boss"
        if not is_mvp and not is_boss_class:
            continue

        kind = "MVP" if is_mvp else "Boss"
        hp0 = m.get("Hp")
        vals0 = {f: m.get(f) for f in INTENSITY_FIELDS}
        if hp0 is None and all(v is None for v in vals0.values()):
            continue

        hp_m = HP_MULT
        if mid not in HP_BOOST_SKIP:
            hp_m *= HP_BOOST
        atk_m = INTENSITY_MULT
        if mid in r_boss_ids:
            hp_m *= R_BOSS_EXTRA
            atk_m *= R_BOSS_EXTRA

        scaled = {
            "Hp": scale_int(hp0, hp_m, is_hp=True) if hp0 is not None else None,
        }
        for f in INTENSITY_FIELDS:
            scaled[f] = (
                scale_int(vals0[f], atk_m, is_def=f in ("Defense", "MagicDefense"))
                if vals0[f] is not None
                else None
            )

        rows.append(
            {
                "Id": mid,
                "AegisName": m.get("AegisName", ""),
                "Name": m.get("Name", ""),
                "Kind": kind,
                "Hp0": hp0,
                "Attack0": vals0["Attack"],
                "Attack20": vals0["Attack2"],
                "Defense0": vals0["Defense"],
                "MagicDefense0": vals0["MagicDefense"],
                "Hp": scaled["Hp"],
                "Attack": scaled["Attack"],
                "Attack2": scaled["Attack2"],
                "Defense": scaled["Defense"],
                "MagicDefense": scaled["MagicDefense"],
                "HpMult": hp_m,
                "IntensityMult": atk_m,
            }
        )

    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "Id",
                "AegisName",
                "Name",
                "Kind",
                "Hp0",
                "Attack0",
                "Attack20",
                "Defense0",
                "MagicDefense0",
                "Hp",
                "Attack",
                "Attack2",
                "Defense",
                "MagicDefense",
                "HpMult",
                "IntensityMult",
            ],
        )
        w.writeheader()
        for r in rows:
            w.writerow(r)

    lines = [
        "# Auto-generated: Boss/MVP intensity & HP scale for Free RO (Pandas test)",
        "# Regenerate: python tools/gen_boss_mvp_scale.py",
        "# Rules:",
        "#   MVP / Boss: Hp x2 (x1.3 more since 2026-10-09, except HP_BOOST_SKIP), Attack/Attack2/Defense/MagicDefense x1.3",
        "#   R-section Boss/MVP (空野外/空圖補怪): above result x0.8 more",
        "#   MVP (Modes.Mvp or MvpExp>0) wins over Boss label (no stack)",
        "# Intensity fields: Attack, Attack2, Defense, MagicDefense.",
        "# Def/Mdef clamp [-128,127]. Exp/Drops/Str~Luk NOT scaled.",
        "# Baseline: db/import/mob_db_boss_mvp_scale_baseline.csv",
        "# Loaded AFTER db/import/mob_db.yml so custom import stats are the base.",
        "",
        "Header:",
        "  Type: MOB_DB",
        "  Version: 3",
        "",
        "Body:",
    ]

    mvp_n = boss_n = r_extra_n = 0
    for r in rows:
        if r["Kind"] == "MVP":
            mvp_n += 1
        else:
            boss_n += 1
        if r["Id"] in r_boss_ids:
            r_extra_n += 1
        lines.append(
            f"  # {r['Kind']} {r['AegisName']} | base Hp={r['Hp0']} "
            f"Atk={r['Attack0']}/{r['Attack20']} Def={r['Defense0']}/{r['MagicDefense0']} "
            f"-> Hp*{r['HpMult']:g} intensity*{r['IntensityMult']:g}"
        )
        lines.append(f"  - Id: {r['Id']}")
        for key in ("Hp", "Attack", "Attack2", "Defense", "MagicDefense"):
            if r[key] is not None:
                lines.append(f"    {key}: {r[key]}")

    text = "\n".join(lines) + "\n"
    OUT_YML.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))

    print(
        f"Wrote {OUT_YML.relative_to(ROOT)} entries={len(rows)} "
        f"MVP={mvp_n} Boss={boss_n} R_extra_x0.8={r_extra_n}"
    )
    print(f"Wrote {OUT_CSV.relative_to(ROOT)}")

    samples = ["BAPHOMET", "EDDGA", "ANGELING", "MASTERING", "OSIRIS", "DUMMY_150", "SCORPION", "KRAKEN"]
    by_name = {r["AegisName"]: r for r in rows}
    for aid in samples:
        r = by_name.get(aid)
        if r is None:
            print(f"  {aid}: (not scaled / normal mob)")
        else:
            print(
                f"  {aid}: {r['Kind']} Hp {r['Hp0']}->{r['Hp']} "
                f"Atk {r['Attack0']}/{r['Attack20']}->{r['Attack']}/{r['Attack2']} "
                f"Def {r['Defense0']}/{r['MagicDefense0']}->{r['Defense']}/{r['MagicDefense']}"
            )


if __name__ == "__main__":
    main()
