# -*- coding: utf-8 -*-
"""Clamp robe .act sprite indices that exceed paired .spr frame count (client 0xc0000005).

Cause: some job .act files reference sprIndex >= N while sharing root robe .spr with only N frames.
Client CPc::RenderRobe has no bounds check → dirty pointer → crash.

Default: fix known crash robes under 自由仙境 data\\sprite\\로브, pack overlay GRF
(higher DATA.INI priority than freero_ext.grf), and optionally patch DATA.INI.
"""
from __future__ import annotations

import argparse
import shutil
import struct
import sys
import time
import zlib
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

FREERO = Path(r"C:\Users\adi\Desktop") / "\u81ea\u7531\u4ed9\u5883"
ROBE_KR = "\ub85c\ube0c"  # 로브
ROBE_DIR = FREERO / "data" / "sprite" / ROBE_KR.encode("cp949").decode("latin-1")

# Gemini crash set + same-folder siblings that also OOB on shared 9-frame spr
DEFAULT_ROBES = [
    "lop_bunny_cloak",
    "c_guardian_angelwing",
    "2022rtc_v_coat1",
    "2022rtc_v_coat2",
    "2022rtc_v_coat3",
    "2022rtc_v_coat4",
    "c_2022rtc_v_coat1",
    "c_2022rtc_v_coat2",
    "c_2022rtc_v_coat3",
    "c_2022rtc_v_coat4",
    "c_school_bag_pu",
]

HEADER_LEN = 46


def spr_frame_count(data: bytes) -> int:
    if len(data) < 8 or data[:2] != b"SP":
        return -1
    ver = struct.unpack_from("<H", data, 2)[0]
    n_pal = struct.unpack_from("<H", data, 4)[0]
    n_rgba = struct.unpack_from("<H", data, 6)[0] if ver >= 0x200 else 0
    return int(n_pal) + int(n_rgba)


def pick_root_spr(robe: Path) -> Path | None:
    sprs = [p for p in robe.glob("*.spr") if "doram" not in p.name.lower()]
    if not sprs:
        sprs = list(robe.glob("*.spr"))
    if not sprs:
        return None
    for p in sprs:
        if p.stem.lower() == robe.name.lower():
            return p
    return sprs[0]


def resolve_spr_for_act(act: Path, root_spr: Path | None) -> tuple[Path | None, int]:
    own = act.with_suffix(".spr")
    if own.is_file():
        return own, spr_frame_count(own.read_bytes())
    if root_spr is not None and root_spr.is_file():
        return root_spr, spr_frame_count(root_spr.read_bytes())
    return None, -1


def act_max_index(data: bytes) -> int | None:
    if len(data) < 16 or data[:2] != b"AC":
        return None
    version = data[2] / 10.0 + data[3]
    n_actions = struct.unpack_from("<H", data, 4)[0]
    off = 16
    max_idx = -1
    try:
        for _a in range(n_actions):
            n_frames = struct.unpack_from("<I", data, off)[0]
            off += 4
            for _f in range(n_frames):
                off += 32
                n_lay = struct.unpack_from("<I", data, off)[0]
                off += 4
                for _L in range(n_lay):
                    spr_idx = struct.unpack_from("<i", data, off + 8)[0]
                    off += 16
                    if version >= 2.0:
                        off += 4  # color
                        off += 4  # scaleX
                        if version > 2.3:
                            off += 4  # scaleY
                        off += 8  # angle + spr_type
                        if version >= 2.5:
                            off += 8
                    if spr_idx >= 0:
                        max_idx = max(max_idx, spr_idx)
                if version >= 2.0:
                    off += 4
                if version >= 2.3:
                    n_ap = struct.unpack_from("<i", data, off)[0]
                    off += 4
                    if n_ap < 0 or n_ap > 10000:
                        return max_idx
                    off += n_ap * 16
    except struct.error:
        return max_idx
    return max_idx


def clamp_act(data: bytes, max_valid: int) -> tuple[bytes, int]:
    """Return (new_bytes, n_clamped). max_valid = spr_frames - 1."""
    if max_valid < 0 or len(data) < 16 or data[:2] != b"AC":
        return data, 0
    out = bytearray(data)
    version = data[2] / 10.0 + data[3]
    n_actions = struct.unpack_from("<H", data, 4)[0]
    off = 16
    clamped = 0
    for _a in range(n_actions):
        n_frames = struct.unpack_from("<I", out, off)[0]
        off += 4
        for _f in range(n_frames):
            off += 32
            n_lay = struct.unpack_from("<I", out, off)[0]
            off += 4
            for _L in range(n_lay):
                idx_off = off + 8
                spr_idx = struct.unpack_from("<i", out, idx_off)[0]
                if spr_idx > max_valid:
                    struct.pack_into("<i", out, idx_off, max_valid)
                    clamped += 1
                off += 16
                if version >= 2.0:
                    off += 4
                    off += 4
                    if version > 2.3:
                        off += 4
                    off += 8
                    if version >= 2.5:
                        off += 8
            if version >= 2.0:
                off += 4
            if version >= 2.3:
                n_ap = struct.unpack_from("<i", out, off)[0]
                off += 4
                if n_ap < 0 or n_ap > 10000:
                    break
                off += n_ap * 16
    return bytes(out), clamped


def encode_grf_path(parts: list[str]) -> bytes:
    """Build GRF path bytes.

    On TW Windows, CP949 robe gender dirs show up as Latin-1 mojibake (³²/¿©);
    encoding those names as latin-1 recovers the original CP949 bytes that freero_ext uses.
    """
    segs: list[bytes] = []
    for p in parts:
        if p in (ROBE_KR, "로브", "·Îºê"):
            segs.append(ROBE_KR.encode("cp949"))
            continue
        try:
            segs.append(p.encode("ascii"))
            continue
        except UnicodeEncodeError:
            pass
        try:
            segs.append(p.encode("latin-1"))
            continue
        except UnicodeEncodeError:
            segs.append(p.encode("cp949", errors="replace"))
    return b"\\".join(segs)


def pack_overlay(files: list[tuple[bytes, Path]], out_grf: Path) -> dict:
    """Pack (grf_path_bytes, disk_path) into GRF 0x200."""
    out_grf.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_grf.with_suffix(out_grf.suffix + ".partial")
    if tmp.exists():
        tmp.unlink()

    entries: list[tuple[bytes, int, int, int, int]] = []
    t0 = time.time()
    with open(tmp, "wb") as f:
        f.write(b"\x00" * HEADER_LEN)
        data_base = HEADER_LEN
        for name, disk in files:
            raw = disk.read_bytes()
            compressed = zlib.compress(raw, 9)
            offset = f.tell() - data_base
            f.write(compressed)
            entries.append((name, len(compressed), len(compressed), len(raw), offset))

        table = bytearray()
        for name, csz, asz, rsz, offset in entries:
            table += name + b"\x00"
            table += struct.pack("<III", csz, asz, rsz)
            table += struct.pack("<B", 1)
            table += struct.pack("<I", offset)
        table_z = zlib.compress(bytes(table), 9)
        table_offset = f.tell() - data_base
        f.write(struct.pack("<II", len(table_z), len(table)))
        f.write(table_z)

        enc_flag = bytes(range(15))
        seed = 0
        encoded_count = len(entries) + 7
        header = (
            b"Master of Magic"
            + enc_flag
            + struct.pack("<I", table_offset)
            + struct.pack("<II", seed, encoded_count)
            + struct.pack("<I", 0x200)
        )
        assert len(header) == HEADER_LEN
        f.seek(0)
        f.write(header)

    if out_grf.exists():
        out_grf.unlink()
    tmp.rename(out_grf)
    return {
        "files": len(entries),
        "grf_size": out_grf.stat().st_size,
        "seconds": time.time() - t0,
        "path": str(out_grf),
    }


def ensure_data_ini_overlay(data_ini: Path, grf_name: str) -> bool:
    """Insert grf_name as high-priority entry before freero_ext.grf. Returns True if changed."""
    raw = data_ini.read_bytes()
    text = raw.decode("ascii", errors="surrogateescape")
    lines = text.splitlines()
    # strip existing overlay lines
    cleaned = []
    for ln in lines:
        if ln.strip().lower().endswith("=" + grf_name.lower()):
            continue
        cleaned.append(ln)

    # rebuild [Data] numbered list
    body: list[str] = []
    header = []
    in_data = False
    values: list[str] = []
    for ln in cleaned:
        if ln.strip().lower() == "[data]":
            in_data = True
            header.append(ln)
            continue
        if not in_data:
            header.append(ln)
            continue
        if "=" in ln:
            _k, v = ln.split("=", 1)
            values.append(v.strip())
        else:
            body.append(ln)

    # place overlay right before freero_ext.grf if present, else after custom_sets_look / near top
    values = [v for v in values if v.lower() != grf_name.lower()]
    insert_at = 0
    for i, v in enumerate(values):
        if v.lower() == "freero_ext.grf":
            insert_at = i
            break
        if v.lower() in ("custom_sets_look.grf", "free.grf", "freero_wug.grf"):
            insert_at = i + 1
    values.insert(insert_at, grf_name)

    out_lines = header[:]
    if not any(ln.strip().lower() == "[data]" for ln in out_lines):
        out_lines.append("[Data]")
    for i, v in enumerate(values, 1):
        out_lines.append(f"{i}={v}")
    out_lines.extend(body)
    new = "\r\n".join(out_lines) + "\r\n"
    new_b = new.encode("ascii", errors="surrogateescape")
    if new_b == raw:
        return False
    bak = data_ini.with_suffix(data_ini.suffix + f".bak_robe_oob_{time.strftime('%Y%m%d_%H%M%S')}")
    shutil.copy2(data_ini, bak)
    data_ini.write_bytes(new_b)
    print(f"DATA.INI updated (backup {bak.name})")
    return True


def fix_robe(robe: Path, backup_root: Path) -> list[Path]:
    """Clamp bad acts in one robe folder. Returns list of fixed act paths."""
    root_spr = pick_root_spr(robe)
    fixed: list[Path] = []
    if root_spr is None:
        print(f"[skip] {robe.name}: no root spr")
        return fixed

    for act in sorted(robe.rglob("*.act")):
        spr_path, fc = resolve_spr_for_act(act, root_spr)
        if fc <= 0:
            continue
        raw = act.read_bytes()
        mx = act_max_index(raw)
        if mx is None or mx < fc:
            continue
        new, nclamp = clamp_act(raw, fc - 1)
        if nclamp <= 0:
            continue
        rel = act.relative_to(robe)
        bak = backup_root / robe.name / rel
        bak.parent.mkdir(parents=True, exist_ok=True)
        if not bak.exists():
            shutil.copy2(act, bak)
        act.write_bytes(new)
        mx2 = act_max_index(new)
        print(
            f"  FIX {robe.name}/{rel.as_posix()} max {mx}->{mx2} "
            f"spr={fc} via={spr_path.name if spr_path else '?'} clamped={nclamp}"
        )
        fixed.append(act)
    return fixed


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--robe-dir", type=Path, default=ROBE_DIR)
    ap.add_argument("--robes", nargs="*", default=DEFAULT_ROBES)
    ap.add_argument("--all-robes", action="store_true", help="scan every robe folder")
    ap.add_argument("--no-grf", action="store_true")
    ap.add_argument("--no-data-ini", action="store_true")
    ap.add_argument(
        "--overlay-name",
        default="freero_robe_actfix.grf",
        help="overlay GRF filename under 自由仙境",
    )
    args = ap.parse_args()

    robe_dir: Path = args.robe_dir
    if not robe_dir.is_dir():
        print(f"ERROR: robe dir missing: {robe_dir}")
        return 1

    stamp = time.strftime("%Y%m%d_%H%M%S")
    backup_root = FREERO / "backup" / f"robe_act_oob_{stamp}"
    backup_root.mkdir(parents=True, exist_ok=True)

    if args.all_robes:
        robes = sorted([p.name for p in robe_dir.iterdir() if p.is_dir()])
    else:
        robes = list(args.robes)

    all_fixed: list[Path] = []
    for name in robes:
        robe = robe_dir / name
        if not robe.is_dir():
            print(f"[missing] {name}")
            continue
        print(f"== {name}")
        all_fixed.extend(fix_robe(robe, backup_root))

    print(f"Fixed acts: {len(all_fixed)}  backup: {backup_root}")

    if not all_fixed:
        print("Nothing to pack.")
        return 0

    if not args.no_grf:
        files: list[tuple[bytes, Path]] = []
        for act in all_fixed:
            # act is under robe_dir/<robe>/[gender]/file.act
            rel = act.relative_to(robe_dir)
            parts = ["data", "sprite", ROBE_KR, *[str(x) for x in rel.parts]]
            files.append((encode_grf_path(parts), act))
        out_grf = FREERO / args.overlay_name
        info = pack_overlay(files, out_grf)
        print(
            f"Overlay GRF: {info['path']} files={info['files']} "
            f"size={info['grf_size']} in {info['seconds']:.1f}s"
        )
        if not args.no_data_ini:
            ensure_data_ini_overlay(FREERO / "DATA.INI", args.overlay_name)

    # verify
    bad_left = 0
    for name in robes:
        robe = robe_dir / name
        if not robe.is_dir():
            continue
        root_spr = pick_root_spr(robe)
        for act in robe.rglob("*.act"):
            _sp, fc = resolve_spr_for_act(act, root_spr)
            mx = act_max_index(act.read_bytes())
            if mx is not None and fc > 0 and mx >= fc:
                bad_left += 1
                print(f"STILL BAD {name}/{act.relative_to(robe)} max={mx} fc={fc}")
    print(f"Remaining OOB in target robes: {bad_left}")
    return 0 if bad_left == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())
