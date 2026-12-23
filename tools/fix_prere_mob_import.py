# -*- coding: utf-8 -*-
"""Pre-Re 相容：修正／過濾從 RE 匯入的 mob_db 條目。

Pre-Re（#define PRERE）下：
  - Defense / MagicDefense：signed char → [-128, 127]（DEFTYPE_MIN/MAX = CHAR_MIN/MAX）
  - Ai：須對應 MONSTER_TYPE_XX（兩位數字，如 04；單數字 4 會變成 Unknown → 06）
  - Attack／Attack2：Pre 語意為物攻 min/max；RE 的 Attack2=MATK 應改成與 Attack 同值

用法：
  python tools/fix_prere_mob_import.py
  python tools/fix_prere_mob_import.py --path db/import/mob_db.yml
"""
from __future__ import annotations

import argparse
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEF_MIN, DEF_MAX = -128, 127
VALID_AI = {
    "01", "02", "03", "04", "05", "06", "07", "08", "09",
    "10", "11", "12", "13", "17", "19", "20", "21", "24", "25", "26", "27",
}
SECTION_START = "# === 空圖補怪 RE-only"
SECTION_END = "# === END 空圖補怪 RE-only ==="


def normalize_ai(ai: str) -> tuple[str, str]:
    """回傳 (新值, 動作: pad|default|ok)。"""
    old = ai.strip()
    ai = old
    if ai.isdigit() and len(ai) == 1:
        ai = "0" + ai
        action = "pad"
    else:
        action = "ok"
    if ai not in VALID_AI:
        return "06", "default"
    if action == "pad":
        return ai, "pad"
    return ai, "ok"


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


def fix_section(sec: str) -> tuple[str, dict]:
    stats = {
        "def_capped": 0,
        "mdef_capped": 0,
        "ai_padded": 0,
        "ai_defaulted": 0,
        "atk2_aligned": 0,
        "mobs_touched": set(),
    }
    lines = sec.splitlines(keepends=True)
    cur_id = None
    pending_atk = None  # (line_index, atk_value) after Attack, waiting Attack2
    out = list(lines)

    for i, line in enumerate(lines):
        m_id = re.match(r"^  - Id:\s*(\d+)", line)
        if m_id:
            cur_id = m_id.group(1)
            pending_atk = None
            continue

        m = re.match(r"^(\s+Defense:\s*)(-?\d+)(.*)$", _body(line))
        if m:
            v = int(m.group(2))
            if v < DEF_MIN or v > DEF_MAX:
                nv = max(DEF_MIN, min(DEF_MAX, v))
                out[i] = f"{m.group(1)}{nv}{m.group(3)}{_endl(line)}"
                stats["def_capped"] += 1
                if cur_id:
                    stats["mobs_touched"].add(cur_id)
            continue

        m = re.match(r"^(\s+MagicDefense:\s*)(-?\d+)(.*)$", _body(line))
        if m:
            v = int(m.group(2))
            if v < DEF_MIN or v > DEF_MAX:
                nv = max(DEF_MIN, min(DEF_MAX, v))
                out[i] = f"{m.group(1)}{nv}{m.group(3)}{_endl(line)}"
                stats["mdef_capped"] += 1
                if cur_id:
                    stats["mobs_touched"].add(cur_id)
            continue

        m = re.match(r"^(\s+Ai:\s*)(\S+)(.*)$", _body(line))
        if m:
            new, action = normalize_ai(m.group(2))
            if new != m.group(2).strip():
                out[i] = f"{m.group(1)}{new}{m.group(3)}{_endl(line)}"
                if action == "pad":
                    stats["ai_padded"] += 1
                else:
                    stats["ai_defaulted"] += 1
                if cur_id:
                    stats["mobs_touched"].add(cur_id)
            continue

        m = re.match(r"^(\s+Attack:\s*)(\d+)(.*)$", _body(line))
        if m:
            pending_atk = (i, int(m.group(2)))
            continue

        m = re.match(r"^(\s+Attack2:\s*)(\d+)(.*)$", _body(line))
        if m and pending_atk is not None:
            atk = pending_atk[1]
            a2 = int(m.group(2))
            if a2 != atk:
                out[i] = f"{m.group(1)}{atk}{m.group(3)}{_endl(line)}"
                stats["atk2_aligned"] += 1
                if cur_id:
                    stats["mobs_touched"].add(cur_id)
            pending_atk = None
            continue

    stats_out = {k: (len(v) if isinstance(v, set) else v) for k, v in stats.items()}
    return "".join(out), stats_out


def fix_text(text: str, whole_file: bool = False) -> tuple[str, dict]:
    if whole_file:
        return fix_section(text)

    start = text.find(SECTION_START)
    end = text.find(SECTION_END)
    if start < 0 or end < 0 or end < start:
        # fallback: whole file
        return fix_section(text)

    end_pos = end + len(SECTION_END)
    sec = text[start:end_pos]
    fixed, stats = fix_section(sec)
    return text[:start] + fixed + text[end_pos:], stats


def process_file(path: Path, bak_tag: str, whole_file: bool = False) -> dict:
    raw = path.read_bytes()
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    while raw.startswith(b"\xef\xbb\xbf"):
        raw = raw[3:]
    text = raw.decode("utf-8")
    fixed, stats = fix_text(text, whole_file=whole_file)
    bak = path.with_name(path.name + f".{bak_tag}")
    shutil.copy2(path, bak)
    out = (b"\xef\xbb\xbf" if had_bom else b"") + fixed.encode("utf-8")
    path.write_bytes(out)
    stats["bak"] = str(bak)
    return stats


def verify_section(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    start = text.find(SECTION_START)
    end = text.find(SECTION_END)
    sec = text[start:end] if start >= 0 and end > start else text
    defs = [int(x) for x in re.findall(r"\n    Defense: (-?\d+)", sec)]
    mdefs = [int(x) for x in re.findall(r"\n    MagicDefense: (-?\d+)", sec)]
    ais = [a.strip() for a in re.findall(r"\n    Ai: (.+)", sec)]
    return {
        "def_out": sum(1 for d in defs if d < DEF_MIN or d > DEF_MAX),
        "mdef_out": sum(1 for d in mdefs if d < DEF_MIN or d > DEF_MAX),
        "bad_ai": sorted({a for a in ais if a not in VALID_AI}),
        "def_max": max(defs) if defs else None,
        "mdef_max": max(mdefs) if mdefs else None,
        "ai_values": sorted(set(ais)),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description="Fix RE mob import for Pre-Re caps")
    ap.add_argument(
        "--path",
        action="append",
        dest="paths",
        help="yml path (可重複)；預設 import + import-tmpl",
    )
    ap.add_argument("--whole-file", action="store_true", help="處理整檔而非僅空圖補怪段")
    args = ap.parse_args()
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    paths = [Path(p) for p in args.paths] if args.paths else [
        ROOT / "db" / "import" / "mob_db.yml",
        ROOT / "db" / "import-tmpl" / "mob_db.yml",
    ]
    for p in paths:
        st = process_file(p, f"bak_prere_cap_{stamp}", whole_file=args.whole_file)
        print(f"FIXED {p}: {st}")
        print(f"VERIFY {p}: {verify_section(p)}")


if __name__ == "__main__":
    main()
