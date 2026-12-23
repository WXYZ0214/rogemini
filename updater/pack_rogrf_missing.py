#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pack files missed by pack_rogrf_split_grf.py (data root maps + loose sprites)."""
from __future__ import annotations

import sys
import time
from pathlib import Path
from typing import List, Tuple

from pack_grf200 import pack_file_list

SOURCE = Path(r"D:\rogrf\data")
OUT = Path(r"D:\web_grf_out")
TARGET = int(2.0 * (1024**3))
HARD_MAX = int(2.55 * (1024**3))
START_INDEX = 9  # web_data_09.grf ...


def collect_missing() -> List[Tuple[Path, str, int]]:
    """(abs, rel_under_data, size)"""
    items: List[Tuple[Path, str, int]] = []

    for f in SOURCE.iterdir():
        if f.is_file():
            items.append((f, f.name, f.stat().st_size))

    for sub in ("sprite", "texture"):
        d = SOURCE / sub
        if not d.is_dir():
            continue
        for f in d.iterdir():
            if f.is_file():
                items.append((f, f"{sub}\\{f.name}", f.stat().st_size))

    # robe root loose (korean folder = CP949 latin-1 mojibake)
    robe_name = bytes.fromhex("b7cebaea").decode("latin-1")
    robe = SOURCE / "sprite" / robe_name
    if robe.is_dir():
        for f in robe.iterdir():
            if f.is_file():
                items.append(
                    (f, f"sprite\\{robe_name}\\{f.name}", f.stat().st_size)
                )

    return items


def bin_files(
    items: List[Tuple[Path, str, int]],
) -> List[List[Tuple[Path, str]]]:
    sorted_items = sorted(items, key=lambda x: x[2], reverse=True)
    bins: List[List[Tuple[Path, str]]] = []
    sizes: List[int] = []
    for path, rel, sz in sorted_items:
        placed = False
        for i, b in enumerate(bins):
            nxt = sizes[i] + sz
            if nxt <= TARGET or (nxt <= HARD_MAX and sizes[i] < TARGET):
                b.append((path, rel))
                sizes[i] = nxt
                placed = True
                break
        if not placed:
            bins.append([(path, rel)])
            sizes.append(sz)
    return bins


def update_data_ini(out: Path, last_index: int) -> None:
    lines = ["[Data]"]
    for i in range(1, last_index + 1):
        lines.append(f"{i - 1}=web_data_{i:02d}.grf")
    (out / "DATA_web.ini").write_text("\n".join(lines) + "\n", encoding="ascii")


def main() -> int:
    print("Collecting missing files...", flush=True)
    items = collect_missing()
    total = sum(x[2] for x in items)
    print(f"  {len(items)} files, {total/1e9:.2f} GB", flush=True)

    bins = bin_files(items)
    plan_lines = [
        f"Generated {time.strftime('%Y-%m-%d %H:%M:%S')} (missing packs)",
        f"Source={SOURCE}",
        f"MissingFiles={len(items)} MissingGB={total/1e9:.2f} Packs={len(bins)}",
        "",
    ]
    for i, b in enumerate(bins):
        idx = START_INDEX + i
        bsz = sum(p.stat().st_size for p, _ in b)
        plan_lines.append(
            f"=== web_data_{idx:02d}.grf  ({bsz/1e9:.2f} GB, {len(b)} files) ==="
        )
        # sample first few
        for _, rel in sorted(b, key=lambda x: x[1])[:8]:
            plan_lines.append(f"  data\\{rel}")
        if len(b) > 8:
            plan_lines.append(f"  ... +{len(b) - 8} more")
        plan_lines.append("")

    plan_path = OUT / "pack_plan_missing.txt"
    plan_path.write_text("\n".join(plan_lines), encoding="utf-8")
    print(plan_path.read_text(encoding="utf-8"), flush=True)

    last = START_INDEX + len(bins) - 1
    for i, b in enumerate(bins):
        idx = START_INDEX + i
        name = f"web_data_{idx:02d}.grf"
        print(f"\n==== Packing {name} ({len(b)} files) ====", flush=True)
        pack_file_list(b, OUT / name, compress_level=1, progress_every=200)
        (OUT / f"pack_{idx:02d}_py.log").write_text(f"OK {name}\n", encoding="utf-8")

    # extend DATA_web.ini to cover 01..last (existing 01-08 + new)
    existing = sorted(OUT.glob("web_data_*.grf"))
    max_idx = 0
    for g in existing:
        try:
            max_idx = max(max_idx, int(g.stem.split("_")[-1]))
        except ValueError:
            pass
    update_data_ini(OUT, max_idx)
    print(f"\nDone. DATA_web.ini now lists web_data_01..{max_idx:02d}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
