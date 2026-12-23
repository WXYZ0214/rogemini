#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Split D:\\rogrf\\data into ~2GB GRF packs (web_data_XX.grf)."""
from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from pack_grf200 import pack_units

TARGET_GB = 2.0
HARD_MAX_GB = 2.55


@dataclass
class Unit:
    rel: str  # relative under data\, using OS path names
    full: Path
    bytes: int


@dataclass
class Bin:
    index: int
    bytes: int = 0
    units: List[Unit] = field(default_factory=list)


def dir_bytes(path: Path) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for fn in files:
            try:
                total += (Path(root) / fn).stat().st_size
            except OSError:
                pass
    return total


def collect_units(source_data: Path) -> List[Unit]:
    units: List[Unit] = []
    sprite = source_data / "sprite"
    if sprite.is_dir():
        for child in sprite.iterdir():
            if not child.is_dir():
                continue
            b = dir_bytes(child)
            if b <= 0:
                continue
            # robe ~6GB — split children
            if b > 5 * (1024**3):
                for sub in child.iterdir():
                    if not sub.is_dir():
                        continue
                    sb = dir_bytes(sub)
                    if sb <= 0:
                        continue
                    units.append(
                        Unit(
                            rel=f"sprite\\{child.name}\\{sub.name}",
                            full=sub,
                            bytes=sb,
                        )
                    )
            else:
                units.append(Unit(rel=f"sprite\\{child.name}", full=child, bytes=b))

    texture = source_data / "texture"
    if texture.is_dir():
        for child in texture.iterdir():
            if not child.is_dir():
                continue
            b = dir_bytes(child)
            if b <= 0:
                continue
            units.append(Unit(rel=f"texture\\{child.name}", full=child, bytes=b))

    skip = {"sprite", "texture"}
    for child in source_data.iterdir():
        if not child.is_dir() or child.name in skip:
            continue
        b = dir_bytes(child)
        if b <= 0:
            continue
        units.append(Unit(rel=child.name, full=child, bytes=b))

    return units


def pack_bins(units: List[Unit], target: int, hard_max: int) -> List[Bin]:
    sorted_u = sorted(units, key=lambda u: u.bytes, reverse=True)
    bins: List[Bin] = []
    for u in sorted_u:
        if u.bytes > hard_max:
            print(f"[warn] unit exceeds hard max ({u.bytes/1e9:.2f}GB): {u.rel}")
        placed = False
        for b in bins:
            nxt = b.bytes + u.bytes
            if nxt <= target or (nxt <= hard_max and b.bytes < target):
                b.units.append(u)
                b.bytes = nxt
                placed = True
                break
        if not placed:
            bins.append(Bin(index=len(bins) + 1, bytes=u.bytes, units=[u]))
    return bins


def write_plan(bins: List[Bin], path: Path, source: Path) -> None:
    lines = [
        f"Generated {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Source={source}",
        f"TargetGB={TARGET_GB} HardMaxGB={HARD_MAX_GB} Packs={len(bins)}",
        "",
    ]
    for b in bins:
        lines.append(
            f"=== web_data_{b.index:02d}.grf  ({b.bytes/1e9:.2f} GB, {len(b.units)} units) ==="
        )
        for u in sorted(b.units, key=lambda x: x.rel):
            lines.append(f"  {u.bytes/1e9:8.2f} GB  data\\{u.rel}")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def write_data_ini(out_dir: Path, count: int) -> None:
    # Higher number = higher priority in RO (last wins). Put custom packs last.
    lines = ["[Data]", "0=data.grf"]
    # For web-only deployment these ARE the data; list all web packs.
    lines = ["[Data]"]
    for i in range(1, count + 1):
        lines.append(f"{i-1}=web_data_{i:02d}.grf")
    (out_dir / "DATA_web.ini").write_text("\n".join(lines) + "\n", encoding="ascii")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=r"D:\rogrf\data")
    ap.add_argument("--out", default=r"D:\web_grf_out")
    ap.add_argument("--plan-only", action="store_true")
    ap.add_argument("--only", type=int, default=0, help="Only pack this index (1-based)")
    ap.add_argument("--level", type=int, default=1)
    args = ap.parse_args()

    source = Path(args.source)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    print("Scanning folder sizes (may take a few minutes)...", flush=True)
    units = collect_units(source)
    target = int(TARGET_GB * (1024**3))
    hard = int(HARD_MAX_GB * (1024**3))
    bins = pack_bins(units, target, hard)
    plan_path = out_dir / "pack_plan.txt"
    write_plan(bins, plan_path, source)
    write_data_ini(out_dir, len(bins))
    print(f"Plan: {plan_path} ({len(bins)} packs, {len(units)} units)", flush=True)
    for b in bins:
        print(f"  web_data_{b.index:02d}.grf  {b.bytes/1e9:.2f} GB  {len(b.units)} units")

    if args.plan_only:
        return 0

    to_run = bins
    if args.only > 0:
        to_run = [b for b in bins if b.index == args.only]
        if not to_run:
            print(f"Pack {args.only} not found", file=sys.stderr)
            return 1

    for b in to_run:
        name = f"web_data_{b.index:02d}.grf"
        grf_path = out_dir / name
        print(f"\n==== Packing {name} ({b.bytes/1e9:.2f} GB) ====", flush=True)
        unit_list = [(u.full, u.rel) for u in b.units]
        log_path = out_dir / f"pack_{b.index:02d}_py.log"
        # tee-ish: reopen stdout append via print already flushed
        t0 = time.time()
        try:
            info = pack_units(unit_list, grf_path, compress_level=args.level)
            log_path.write_text(
                f"OK {info}\n", encoding="utf-8"
            )
        except Exception as e:
            log_path.write_text(f"FAIL {e}\n", encoding="utf-8")
            print(f"FAIL {name}: {e}", file=sys.stderr)
            return 1
        print(f"  elapsed {time.time()-t0:.1f}s", flush=True)

    print(f"\nDone. Output in {out_dir}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
