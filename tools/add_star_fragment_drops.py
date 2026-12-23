# -*- coding: utf-8 -*-
"""為本服 R後（RE-only）怪物加上 Star_Fragment 掉落。

範圍（與 Suit_Fragment／空圖補怪慣例對齊，並含空野外 R-only 完整條目）：
  - `# === 空野外刷怪 R-only` ～ `# === 空圖補怪 RE-only`：僅完整怪（有 Level）
  - `# === 空圖補怪 RE-only` ～ `# === END 空圖補怪 RE-only ===`：含 abyss 強化龍

略過：JapaneseName stub、官方 pre-re 本體、自訂 RIFT／Wolfchev 段。
欄位：MAX_MOB_DROP=10；已滿或無 Drops 則略過並列出。
機率：Rate 60（=0.6%，基準 10000）。

用法：
  python tools/add_star_fragment_drops.py
  python tools/add_star_fragment_drops.py --dry-run
"""
from __future__ import annotations

import argparse
import re
import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOB_DB = ROOT / "db" / "import" / "mob_db.yml"
MOB_DB_TMPL = ROOT / "db" / "import-tmpl" / "mob_db.yml"

ITEM = "Star_Fragment"
RATE = 60
MAX_DROPS = 10

MARK_YF = "# === 空野外刷怪 R-only"
MARK_RE = "# === 空圖補怪 RE-only"
MARK_END = "# === END 空圖補怪 RE-only ==="

ID_RE = re.compile(r"^  - Id:\s*(\d+)\s*$")
AEGIS_RE = re.compile(r"^    AegisName:\s*(\S+)")
LEVEL_RE = re.compile(r"^    Level:")
DROPS_HDR_RE = re.compile(r"^    Drops:\s*$")
ITEM_RE = re.compile(r"^(\s+)- Item:\s*(\S+)")
FIELD_RE = re.compile(r"^    [A-Za-z]")


def _endl(line: str) -> str:
    if line.endswith("\r\n"):
        return "\r\n"
    if line.endswith("\n"):
        return "\n"
    return "\n"


def find_marker(lines: list[str], prefix: str) -> int:
    for i, line in enumerate(lines):
        if line.startswith(prefix):
            return i
    raise SystemExit(f"marker not found: {prefix}")


def parse_mobs(lines: list[str], start: int, end: int) -> list[dict]:
    mobs: list[dict] = []
    i = start
    while i < end:
        m = ID_RE.match(lines[i])
        if not m:
            i += 1
            continue
        mid = int(m.group(1))
        aegis = ""
        has_level = False
        drops: list[tuple[str, str]] = []  # (indent, item)
        drop_line_idxs: list[int] = []
        in_drops = False
        drops_hdr_idx = -1
        j = i + 1
        while j < end and not ID_RE.match(lines[j]) and not lines[j].startswith("# ==="):
            am = AEGIS_RE.match(lines[j])
            if am:
                aegis = am.group(1)
            if LEVEL_RE.match(lines[j]):
                has_level = True
            if DROPS_HDR_RE.match(lines[j]):
                in_drops = True
                drops_hdr_idx = j
                j += 1
                continue
            if in_drops:
                if FIELD_RE.match(lines[j]) and not lines[j].lstrip().startswith("-"):
                    in_drops = False
                else:
                    im = ITEM_RE.match(lines[j])
                    if im:
                        drops.append((im.group(1), im.group(2)))
                        drop_line_idxs.append(j)
            j += 1
        mobs.append(
            {
                "id": mid,
                "aegis": aegis,
                "full": has_level,
                "drops": drops,
                "drop_line_idxs": drop_line_idxs,
                "drops_hdr_idx": drops_hdr_idx,
                "start": i,
                "end": j,
            }
        )
        i = j
    return mobs


def last_drop_block_end(lines: list[str], mob: dict) -> int:
    """Return index of last line belonging to the last drop entry (Item/Rate/flags)."""
    if not mob["drop_line_idxs"]:
        raise ValueError("no drops")
    last_item_idx = mob["drop_line_idxs"][-1]
    k = last_item_idx + 1
    end = mob["end"]
    while k < end:
        line = lines[k]
        # continuation under the item (Rate / StealProtected / etc.)
        if re.match(r"^\s+(Rate|StealProtected|RandomOptionGroup|Index):", line):
            k += 1
            continue
        break
    return k - 1


def insert_drop(lines: list[str], mob: dict) -> str:
    """Insert Star_Fragment after last drop; return newline style used."""
    indent = mob["drops"][-1][0] if mob["drops"] else "    "
    # Prefer matching existing item indent; 空野外/abyss often use 6 spaces
    if mob["drop_line_idxs"]:
        indent = ITEM_RE.match(lines[mob["drop_line_idxs"][-1]]).group(1)  # type: ignore
    else:
        indent = "    "
    endl = _endl(lines[mob["start"]])
    insert_at = last_drop_block_end(lines, mob) + 1
    block = [
        f"{indent}- Item: {ITEM}{endl}",
        f"{indent}  Rate: {RATE}{endl}",
    ]
    for offset, bline in enumerate(block):
        lines.insert(insert_at + offset, bline)
    return endl


def process(path: Path, dry_run: bool) -> dict:
    raw = path.read_bytes()
    # Preserve BOM if present
    text = raw.decode("utf-8-sig")
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    # Keep original newlines as splitlines(True) after decode
    # Re-read as text with newlines
    if had_bom:
        content = raw[3:].decode("utf-8")
    else:
        content = raw.decode("utf-8")
    lines = content.splitlines(True)
    if lines and not lines[-1].endswith(("\n", "\r")):
        # last line without newline — keep as-is
        pass

    yf = find_marker(lines, MARK_YF)
    re_s = find_marker(lines, MARK_RE)
    re_e = find_marker(lines, MARK_END)

    sections = [
        ("空野外 R-only", yf, re_s),
        ("空圖補怪 RE-only", re_s, re_e + 1),
    ]

    added: list[tuple[int, str, str]] = []
    skipped_full: list[tuple[int, str, int, str]] = []
    skipped_nodrop: list[tuple[int, str, str]] = []
    skipped_stub = 0
    already = 0

    # Process from bottom to top so inserts don't shift earlier indices
    all_targets: list[tuple[str, dict]] = []
    for label, s, e in sections:
        for mob in parse_mobs(lines, s, e):
            all_targets.append((label, mob))

    for label, mob in reversed(all_targets):
        if not mob["full"]:
            skipped_stub += 1
            continue
        items = [d[1] for d in mob["drops"]]
        if ITEM in items:
            already += 1
            continue
        n = len(mob["drops"])
        if n == 0:
            skipped_nodrop.append((mob["id"], mob["aegis"], label))
            continue
        if n >= MAX_DROPS:
            skipped_full.append((mob["id"], mob["aegis"], n, label))
            continue
        if not dry_run:
            insert_drop(lines, mob)
        added.append((mob["id"], mob["aegis"], label))

    result = {
        "added": list(reversed(added)),
        "skipped_full": list(reversed(skipped_full)),
        "skipped_nodrop": list(reversed(skipped_nodrop)),
        "skipped_stub": skipped_stub,
        "already": already,
    }

    if dry_run:
        return result

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = path.with_name(path.name + f".bak_starfrag_{stamp}")
    shutil.copy2(path, bak)
    result["backup"] = str(bak)

    out = "".join(lines)
    data = out.encode("utf-8")
    if had_bom:
        data = b"\xef\xbb\xbf" + data
    path.write_bytes(data)
    return result


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-tmpl", action="store_true", help="只改 import，不同步 import-tmpl")
    args = ap.parse_args()

    print(f"target: {MOB_DB}")
    r = process(MOB_DB, dry_run=args.dry_run)
    print(f"added={len(r['added'])} already={r['already']} stub_skip={r['skipped_stub']}")
    print(f"full10_skip={len(r['skipped_full'])} nodrop_skip={len(r['skipped_nodrop'])}")
    if r.get("backup"):
        print(f"backup: {r['backup']}")
    if r["skipped_full"]:
        print("FULL slots:")
        for mid, aegis, n, label in r["skipped_full"]:
            print(f"  {mid} {aegis} drops={n} [{label}]")
    if r["skipped_nodrop"]:
        print("NO Drops:")
        for mid, aegis, label in r["skipped_nodrop"]:
            print(f"  {mid} {aegis} [{label}]")

    by_sec: dict[str, int] = {}
    for _, _, label in r["added"]:
        by_sec[label] = by_sec.get(label, 0) + 1
    print("added by section:", by_sec)

    if not args.dry_run and not args.no_tmpl and MOB_DB_TMPL.exists():
        shutil.copy2(MOB_DB, MOB_DB_TMPL)
        print(f"synced: {MOB_DB_TMPL}")


if __name__ == "__main__":
    main()
