# -*- coding: utf-8 -*-
"""將本服 R 後怪戰鬥數值重對齊到「Pre-Re 強化怪」量級（保留 R 外觀）。

背景：
  - R 後怪＝`db/import/mob_db.yml`「空野外刷怪 R-only」＋「空圖補怪 RE-only」完整條目
  - 外觀靠 Mob Id／客戶端 sprite（條目無 Sprite／View 欄）→ 不改 Id＝仍是 R 皮
  - 先前已對戰鬥欄 ×0.9、×0.8，高階（尤其 Lv140+）HP 仍遠高於 Pre-Re

策略（2026-09-18）：
  - 以 Pre-Re 一般怪（非 Boss／MVP、Hp>=500）建 Lv 曲線（視窗中位數）
  - 目標＝曲線 × ENHANCE(1.15)；Lv>PRE_LV_CAP 時以 CAP 值再 ×(1+GROWTH*(Lv-CAP))
  - 只下修：new = min(current, target)；不抬高已較弱的怪
  - 只動戰鬥相關：Hp／Attack／Attack2／Defense／MagicDefense／Str～Luk
  - 不動：Level／Exp／JobExp／MvpExp／Drops／Element／Size／Race／Ai／Modes／
    WalkSpeed／AttackDelay／Motion／Range 等（經驗與掉落維持；Aspd 動畫不動）
  - 略過：JapaneseName stub、自創龍 31015／31016
  - Boss／MVP：同樣重對齊 import 基底後，請再跑 `gen_boss_mvp_scale.py`
    （scale 檔仍套 Hp×2／強度×1.3，R 段再×0.8）

用法：
  python tools/retarget_reonly_prere_enhance.py
  python tools/retarget_reonly_prere_enhance.py --dry-run
"""
from __future__ import annotations

import argparse
import re
import shutil
import statistics as st
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRE_PATH = ROOT / "db" / "pre-re" / "mob_db.yml"
IMP_PATH = ROOT / "db" / "import" / "mob_db.yml"
TMPL_PATH = ROOT / "db" / "import-tmpl" / "mob_db.yml"

MARK_YF = "# === 空野外刷怪 R-only"
MARK_RE = "# === 空圖補怪 RE-only"
MARK_END = "# === END 空圖補怪 RE-only ==="
SKIP_IDS = {31015, 31016}

ENHANCE = 1.15
PRE_LV_CAP = 114
GROWTH_COMBAT = 0.02  # Hp／Atk 超過 Pre 上限後每級 +2%
GROWTH_DEF = 0.01
GROWTH_STAT = 0.01
DEF_MIN, DEF_MAX = -128, 127
WINDOW = 3  # Pre 曲線視窗 ±3 Lv

COMBAT_FIELDS = (
    "Hp",
    "Attack",
    "Attack2",
    "Defense",
    "MagicDefense",
    "Str",
    "Agi",
    "Vit",
    "Int",
    "Dex",
    "Luk",
)
FIELD_RE = re.compile(
    r"^(    )(" + "|".join(sorted(COMBAT_FIELDS, key=len, reverse=True)) + r"):\s*(-?\d+)\s*$"
)
ID_RE = re.compile(r"^  - Id:\s*(\d+)")
LEVEL_RE = re.compile(r"^    Level:\s*(\d+)")
CLASS_BOSS_RE = re.compile(r"^    Class:\s*Boss\s*$")
MVP_MODE_RE = re.compile(r"^      Mvp:\s*[Tt]rue\s*$")
MVP_EXP_RE = re.compile(r"^    MvpExp:\s*(\d+)\s*$")


def _endl(line: str) -> str:
    if line.endswith("\r\n"):
        return "\r\n"
    if line.endswith("\n"):
        return "\n"
    return ""


def _body(line: str) -> str:
    if line.endswith("\r\n"):
        return line[:-2]
    if line.endswith("\n"):
        return line[:-1]
    return line


def parse_pre_normals(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    out: list[dict] = []
    for b in re.split(r"(?=^  - Id:)", text, flags=re.M):
        if "Level:" not in b:
            continue
        boss = bool(
            CLASS_BOSS_RE.search(_body(b) if False else b)
            or re.search(r"^    Class:\s*Boss\s*$", b, re.M)
            or re.search(r"^      Mvp:\s*[Tt]rue\s*$", b, re.M)
            or re.search(r"^    MvpExp:\s*[1-9]", b, re.M)
        )
        if boss:
            continue

        def g(pat: str, d: int = 0) -> int:
            m = re.search(pat, b, re.M)
            return int(m.group(1)) if m else d

        hp = g(r"^    Hp:\s*(\d+)")
        if hp < 500:
            continue
        out.append(
            {
                "lv": g(r"^    Level:\s*(\d+)"),
                "Hp": hp,
                "Attack": g(r"^    Attack:\s*(\d+)"),
                "Attack2": g(r"^    Attack2:\s*(\d+)"),
                "Defense": g(r"^    Defense:\s*(-?\d+)"),
                "MagicDefense": g(r"^    MagicDefense:\s*(-?\d+)"),
                "Str": g(r"^    Str:\s*(\d+)"),
                "Agi": g(r"^    Agi:\s*(\d+)"),
                "Vit": g(r"^    Vit:\s*(\d+)"),
                "Int": g(r"^    Int:\s*(\d+)"),
                "Dex": g(r"^    Dex:\s*(\d+)"),
                "Luk": g(r"^    Luk:\s*(\d+)"),
            }
        )
    return out


# 達納托斯塔等 Pre Atk 上萬，會把「強化怪」天花板拉爆 → R 怪 Atk 幾乎永不下修。
# 建 Attack／Attack2 曲線時略過 Atk>ATK_OUTLIER 的怪（仍用其 HP／Def／屬性）。
ATK_OUTLIER = 3500


def build_pre_curve(normals: list[dict]) -> dict[str, dict[int, float]]:
    """field -> lv -> median (raw Pre, 尚未 ×ENHANCE)。"""
    by_lv: dict[int, list[dict]] = defaultdict(list)
    for m in normals:
        by_lv[m["lv"]].append(m)

    curve: dict[str, dict[int, float]] = {f: {} for f in COMBAT_FIELDS}
    levels = sorted(by_lv)
    if not levels:
        raise SystemExit("Pre-Re 曲線為空")

    def collect(lv: int, field: str) -> list[int]:
        vals: list[int] = []
        for d in range(-WINDOW, WINDOW + 1):
            for m in by_lv.get(lv + d, []):
                if field in ("Attack", "Attack2") and int(m["Attack"]) > ATK_OUTLIER:
                    continue
                v = int(m[field])
                # Pre 大量 Str／Vit=0 佔位會把強化怪屬性天花板拉成 0
                if field in ("Str", "Agi", "Vit", "Int", "Dex", "Luk") and v <= 0:
                    continue
                vals.append(v)
        if not vals:
            for span in range(WINDOW + 1, 80):
                for d in (-span, span):
                    for m in by_lv.get(lv + d, []):
                        if field in ("Attack", "Attack2") and int(m["Attack"]) > ATK_OUTLIER:
                            continue
                        v = int(m[field])
                        if field in ("Str", "Agi", "Vit", "Int", "Dex", "Luk") and v <= 0:
                            continue
                        vals.append(v)
                if vals:
                    break
        return vals
    for lv in range(1, PRE_LV_CAP + 1):
        for field in COMBAT_FIELDS:
            vals = collect(lv, field)
            if vals:
                curve[field][lv] = float(st.median(vals))
    # 填洞：線性用鄰近已有值
    for field in COMBAT_FIELDS:
        known = sorted(curve[field])
        if not known:
            continue
        for lv in range(1, PRE_LV_CAP + 1):
            if lv in curve[field]:
                continue
            lo = max((k for k in known if k < lv), default=None)
            hi = min((k for k in known if k > lv), default=None)
            if lo is not None and hi is not None:
                t = (lv - lo) / (hi - lo)
                curve[field][lv] = curve[field][lo] * (1 - t) + curve[field][hi] * t
            elif lo is not None:
                curve[field][lv] = curve[field][lo]
            elif hi is not None:
                curve[field][lv] = curve[field][hi]
    return curve


def target_value(curve: dict[str, dict[int, float]], field: str, lv: int) -> int:
    base_lv = min(lv, PRE_LV_CAP)
    base = curve[field].get(base_lv)
    if base is None:
        # 極端後備：用 CAP
        base = curve[field].get(PRE_LV_CAP, 1.0)
    if lv > PRE_LV_CAP:
        if field in ("Defense", "MagicDefense"):
            g = 1.0 + GROWTH_DEF * (lv - PRE_LV_CAP)
        elif field in ("Str", "Agi", "Vit", "Int", "Dex", "Luk"):
            g = 1.0 + GROWTH_STAT * (lv - PRE_LV_CAP)
        else:
            g = 1.0 + GROWTH_COMBAT * (lv - PRE_LV_CAP)
        base = base * g
    scaled = int(round(base * ENHANCE))
    if field in ("Defense", "MagicDefense"):
        return max(DEF_MIN, min(DEF_MAX, scaled))
    if field == "Hp":
        return max(1, scaled)
    return max(0, scaled)


def find_marker(text: str, prefix: str) -> int:
    idx = text.find(prefix)
    if idx < 0:
        raise SystemExit(f"找不到標記: {prefix}")
    return idx


def is_boss_mvp_block(block_lines: list[str]) -> bool:
    has_mvp_mode = False
    mvp_exp = 0
    is_boss = False
    for line in block_lines:
        b = _body(line)
        if MVP_MODE_RE.match(b):
            has_mvp_mode = True
        m = MVP_EXP_RE.match(b)
        if m:
            mvp_exp = int(m.group(1))
        if CLASS_BOSS_RE.match(b):
            is_boss = True
    return has_mvp_mode or mvp_exp > 0 or is_boss


def block_level(block_lines: list[str]) -> int | None:
    for line in block_lines:
        m = LEVEL_RE.match(_body(line))
        if m:
            return int(m.group(1))
    return None


def retarget_section(
    sec: str, curve: dict[str, dict[int, float]], section_name: str
) -> tuple[str, dict]:
    stats = {
        "section": section_name,
        "mobs_touched": 0,
        "mobs_skipped_custom": 0,
        "mobs_skipped_stub": 0,
        "mobs_boss_mvp": 0,
        "fields_changed": 0,
        "field_counts": {f: 0 for f in COMBAT_FIELDS},
        "touched_ids": [],
        "boss_mvp_ids": [],
        "examples": [],
    }
    lines = sec.splitlines(keepends=True)
    blocks: list[tuple[int | None, list[str]]] = []
    cur_id: int | None = None
    cur: list[str] = []
    for line in lines:
        m_id = ID_RE.match(_body(line))
        if m_id:
            if cur:
                blocks.append((cur_id, cur))
            cur_id = int(m_id.group(1))
            cur = [line]
        else:
            if cur_id is None and not blocks and not cur:
                cur = [line]
                cur_id = None
            else:
                cur.append(line)
    if cur:
        blocks.append((cur_id, cur))

    out: list[str] = []
    for mid, block in blocks:
        if mid is None:
            out.extend(block)
            continue
        if mid in SKIP_IDS:
            stats["mobs_skipped_custom"] += 1
            out.extend(block)
            continue
        lv = block_level(block)
        if lv is None:
            stats["mobs_skipped_stub"] += 1
            out.extend(block)
            continue

        boss = is_boss_mvp_block(block)
        if boss:
            stats["mobs_boss_mvp"] += 1
            stats["boss_mvp_ids"].append(mid)

        mob_changed = False
        before: dict[str, int] = {}
        after: dict[str, int] = {}
        new_block: list[str] = []
        for line in block:
            m = FIELD_RE.match(_body(line))
            if not m:
                new_block.append(line)
                continue
            indent, field, raw = m.group(1), m.group(2), int(m.group(3))
            tgt = target_value(curve, field, lv)
            new_val = min(raw, tgt)  # 只下修
            if field in ("Defense", "MagicDefense"):
                new_val = max(DEF_MIN, min(DEF_MAX, new_val))
            if field == "Hp":
                new_val = max(1, new_val)
            else:
                new_val = max(0, new_val)
            before[field] = raw
            after[field] = new_val
            if new_val != raw:
                stats["fields_changed"] += 1
                stats["field_counts"][field] += 1
                mob_changed = True
                new_block.append(f"{indent}{field}: {new_val}{_endl(line)}")
            else:
                new_block.append(line)

        if mob_changed:
            stats["mobs_touched"] += 1
            stats["touched_ids"].append(mid)
            if len(stats["examples"]) < 8:
                stats["examples"].append(
                    {
                        "id": mid,
                        "lv": lv,
                        "boss": boss,
                        "Hp": (before.get("Hp"), after.get("Hp")),
                        "Attack": (before.get("Attack"), after.get("Attack")),
                        "Defense": (before.get("Defense"), after.get("Defense")),
                    }
                )
        out.extend(new_block)

    return "".join(out), stats


def process_file(path: Path, curve: dict[str, dict[int, float]], do_backup: bool, dry: bool):
    raw = path.read_bytes()
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    while raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("utf-8")

    yf = find_marker(text, MARK_YF)
    re_s = find_marker(text, MARK_RE)
    re_e = find_marker(text, MARK_END)
    if not (yf < re_s < re_e):
        raise SystemExit(f"標記順序異常: yf={yf} re_s={re_s} re_e={re_e}")

    end_pos = re_e + len(MARK_END)
    head, sec_yf, sec_re, tail = text[:yf], text[yf:re_s], text[re_s:end_pos], text[end_pos:]

    new_yf, st_yf = retarget_section(sec_yf, curve, "空野外R-only")
    new_re, st_re = retarget_section(sec_re, curve, "空圖補怪RE-only")

    bak_name = None
    if do_backup and not dry:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        bak = path.with_name(path.name + f".bak_prere_enhance_{stamp}")
        shutil.copy2(path, bak)
        bak_name = bak.name

    out_text = head + new_yf + new_re + tail
    if not dry:
        out = (b"\xef\xbb\xbf" if had_bom else b"") + out_text.encode("utf-8")
        path.write_bytes(out)

    for st in (st_yf, st_re):
        st["backup"] = bak_name
        st["path"] = str(path)
        st["dry"] = dry
    return [st_yf, st_re], out_text, had_bom


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-backup", action="store_true")
    ap.add_argument("--path", type=Path, default=IMP_PATH)
    ap.add_argument(
        "--also",
        type=Path,
        nargs="*",
        default=[TMPL_PATH],
        help="額外同步 bytes（預設 import-tmpl）",
    )
    args = ap.parse_args()

    normals = parse_pre_normals(PRE_PATH)
    curve = build_pre_curve(normals)
    print(
        f"Pre curve from {len(normals)} normals; "
        f"Hp@50={curve['Hp'].get(50):.0f} Hp@80={curve['Hp'].get(80):.0f} "
        f"Hp@{PRE_LV_CAP}={curve['Hp'].get(PRE_LV_CAP):.0f} "
        f"ENHANCE={ENHANCE} GROWTH_COMBAT={GROWTH_COMBAT}"
    )
    # 展示幾個目標
    for lv in (100, 120, 140, 160, 200, 255):
        print(
            f"  target Lv{lv}: Hp={target_value(curve,'Hp',lv)} "
            f"Atk={target_value(curve,'Attack',lv)}-{target_value(curve,'Attack2',lv)} "
            f"Def={target_value(curve,'Defense',lv)}"
        )

    stats_list, out_text, had_bom = process_file(
        args.path, curve, do_backup=not args.no_backup, dry=args.dry_run
    )
    total = 0
    for st in stats_list:
        print(f"=== {st['section']} ===")
        print(
            f"touched={st['mobs_touched']} boss_mvp_in_section={st['mobs_boss_mvp']} "
            f"skip_custom={st['mobs_skipped_custom']} skip_stub={st['mobs_skipped_stub']}"
        )
        print(f"fields_changed={st['fields_changed']}")
        touched = {k: v for k, v in st["field_counts"].items() if v}
        print(f"field_counts={touched}")
        for ex in st["examples"]:
            print(f"  eg {ex}")
        total += st["mobs_touched"]
    print(f"TOTAL mobs_touched={total} dry={args.dry_run}")

    if args.dry_run:
        return

    raw_out = (b"\xef\xbb\xbf" if had_bom else b"") + out_text.encode("utf-8")
    # re-read from disk to sync exact bytes
    raw_out = args.path.read_bytes()
    for extra in args.also or []:
        if extra.resolve() == args.path.resolve():
            continue
        if not extra.parent.exists():
            print(f"skip missing parent: {extra}")
            continue
        extra.write_bytes(raw_out)
        print(f"synced bytes -> {extra}")


if __name__ == "__main__":
    main()
