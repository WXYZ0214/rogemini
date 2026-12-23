# -*- coding: utf-8 -*-
"""本服 R 後怪戰鬥數值 ×factor（預設 0.8）。

範圍：
  - `# === 空野外刷怪 R-only` ～ `# === 空圖補怪 RE-only`：僅完整怪（有 Level）
  - `# === 空圖補怪 RE-only` ～ `# === END 空圖補怪 RE-only ===`

只動：Hp / Attack / Attack2 / Defense / MagicDefense
不動：Sp／Str～Luk／Level／Exp／掉落／Range／Ai／Modes／Element 等
Defense／MagicDefense 乘完後 clamp 到 Pre-Re signed char [-128, 127]

略過：
  - 自創龍四 31015／31016
  - Boss／MVP（Modes.Mvp、MvpExp>0、Class:Boss）——改由 mob_db_boss_mvp_scale.yml 套 HP×2／強度×1.3，不叠 ×0.8
  - JapaneseName stub（無 Level）

用法：
  python tools/scale_reonly_mob_combat.py
  python tools/scale_reonly_mob_combat.py --factor 0.8
"""
from __future__ import annotations

import argparse
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEF_MIN, DEF_MAX = -128, 127

MARK_YF = "# === 空野外刷怪 R-only"
MARK_RE = "# === 空圖補怪 RE-only"
MARK_END = "# === END 空圖補怪 RE-only ==="
SKIP_IDS = {31015, 31016}

COMBAT_FIELDS = {
    "Hp",
    "Attack",
    "Attack2",
    "Defense",
    "MagicDefense",
}
FIELD_RE = re.compile(
    r"^(    )(" + "|".join(sorted(COMBAT_FIELDS, key=len, reverse=True)) + r"):\s*(-?\d+)\s*$"
)
ID_RE = re.compile(r"^  - Id:\s*(\d+)")
LEVEL_RE = re.compile(r"^    Level:")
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


def scale_int(val: int, factor: float, field: str) -> int:
    scaled = int(round(val * factor))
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
    """掃描一隻怪的 YAML 區塊是否 Boss／MVP。"""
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


def has_level(block_lines: list[str]) -> bool:
    return any(LEVEL_RE.match(_body(line)) for line in block_lines)


def scale_section(sec: str, factor: float, section_name: str) -> tuple[str, dict]:
    stats = {
        "section": section_name,
        "mobs_scaled": 0,
        "mobs_skipped_boss_mvp": 0,
        "mobs_skipped_custom": 0,
        "mobs_skipped_stub": 0,
        "fields_changed": 0,
        "field_counts": {f: 0 for f in COMBAT_FIELDS},
        "skipped_boss_mvp_ids": [],
        "skipped_custom_ids": [],
        "scaled_ids": [],
    }
    lines = sec.splitlines(keepends=True)

    # 切成區塊：序言 + 各 - Id:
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
                # 段首註解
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
            stats["skipped_custom_ids"].append(mid)
            out.extend(block)
            continue

        if not has_level(block):
            stats["mobs_skipped_stub"] += 1
            out.extend(block)
            continue

        if is_boss_mvp_block(block):
            stats["mobs_skipped_boss_mvp"] += 1
            stats["skipped_boss_mvp_ids"].append(mid)
            out.extend(block)
            continue

        mob_changed = False
        new_block: list[str] = []
        for line in block:
            m = FIELD_RE.match(_body(line))
            if not m:
                new_block.append(line)
                continue
            indent, field, raw = m.group(1), m.group(2), int(m.group(3))
            new_val = scale_int(raw, factor, field)
            if new_val != raw:
                stats["fields_changed"] += 1
                stats["field_counts"][field] += 1
                mob_changed = True
                new_block.append(f"{indent}{field}: {new_val}{_endl(line)}")
            else:
                new_block.append(line)

        if mob_changed:
            stats["mobs_scaled"] += 1
            stats["scaled_ids"].append(mid)
        out.extend(new_block)

    return "".join(out), stats


def process_file(path: Path, factor: float, do_backup: bool) -> list[dict]:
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
    head = text[:yf]
    sec_yf = text[yf:re_s]
    sec_re = text[re_s:end_pos]
    tail = text[end_pos:]

    new_yf, st_yf = scale_section(sec_yf, factor, "空野外R-only")
    new_re, st_re = scale_section(sec_re, factor, "空圖補怪RE-only")

    bak_name = None
    if do_backup:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        bak = path.with_name(path.name + f".bak_re_x08_{stamp}")
        shutil.copy2(path, bak)
        bak_name = bak.name

    out = (b"\xef\xbb\xbf" if had_bom else b"") + (head + new_yf + new_re + tail).encode("utf-8")
    path.write_bytes(out)

    for st in (st_yf, st_re):
        st["backup"] = bak_name
        st["path"] = str(path)
    return [st_yf, st_re]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--factor", type=float, default=0.8)
    ap.add_argument("--no-backup", action="store_true")
    ap.add_argument(
        "--path",
        type=Path,
        default=ROOT / "db" / "import" / "mob_db.yml",
    )
    ap.add_argument(
        "--also",
        type=Path,
        nargs="*",
        default=[ROOT / "db" / "import-tmpl" / "mob_db.yml"],
        help="額外寫入的副本（預設 import-tmpl；開服用 bytes 另同步）",
    )
    args = ap.parse_args()

    stats_list = process_file(args.path, args.factor, do_backup=not args.no_backup)
    total_scaled = 0
    total_boss_skip = 0
    for st in stats_list:
        print(f"=== {st['section']} ===")
        print(f"path={st['path']}")
        print(f"backup={st['backup']}")
        print(
            f"mobs_scaled={st['mobs_scaled']} "
            f"skip_boss_mvp={st['mobs_skipped_boss_mvp']} "
            f"skip_custom={st['mobs_skipped_custom']} "
            f"skip_stub={st['mobs_skipped_stub']}"
        )
        print(f"skipped_boss_mvp_ids={st['skipped_boss_mvp_ids']}")
        print(f"skipped_custom_ids={st['skipped_custom_ids']}")
        print(f"fields_changed={st['fields_changed']}")
        touched = {k: v for k, v in st["field_counts"].items() if v}
        print(f"field_counts={touched}")
        total_scaled += st["mobs_scaled"]
        total_boss_skip += st["mobs_skipped_boss_mvp"]
    print(f"TOTAL scaled={total_scaled} boss_mvp_skipped={total_boss_skip}")

    raw = args.path.read_bytes()
    for extra in args.also or []:
        if extra.resolve() == args.path.resolve():
            continue
        if not extra.parent.exists():
            print(f"skip missing parent: {extra}")
            continue
        extra.write_bytes(raw)
        print(f"synced bytes -> {extra}")


if __name__ == "__main__":
    main()
