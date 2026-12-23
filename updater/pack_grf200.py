#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pack a folder tree into a Ragnarok Online GRF 0x200 archive.

Filenames inside the GRF are encoded for kRO clients:
  - Prefer latin-1 (disk folders that are CP949 bytes shown as Latin-1)
  - Else cp949 (real Hangul Unicode)
  - Else cp950 (custom Big5 / desktop Chinese names)
  - Else utf-8 (last resort)
"""
from __future__ import annotations

import argparse
import os
import struct
import sys
import time
import zlib
from pathlib import Path
from typing import Iterable, List, Tuple

HEADER_LEN = 46
FILE_FLAG = 0x01  # file, no encryption


def encode_component(name: str) -> bytes:
    for enc in ("latin-1", "cp949", "cp950", "utf-8"):
        try:
            return name.encode(enc)
        except UnicodeEncodeError:
            continue
    return name.encode("utf-8", errors="backslashreplace")


def encode_grf_path(parts: Iterable[str]) -> bytes:
    return b"\\".join(encode_component(p) for p in parts if p)


def iter_files(root: Path) -> Iterable[Tuple[Path, List[str]]]:
    """Yield (absolute_path, relative_parts) for every file under root."""
    root = root.resolve()
    for dirpath, _dirnames, filenames in os.walk(root):
        rel_dir = Path(dirpath).resolve().relative_to(root)
        for fn in filenames:
            abs_path = Path(dirpath) / fn
            if rel_dir.parts == (".",) or len(rel_dir.parts) == 0:
                parts = [fn]
            else:
                parts = list(rel_dir.parts) + [fn]
            yield abs_path, parts


def pack_directory(
    source_data: Path,
    out_grf: Path,
    compress_level: int = 1,
    progress_every: int = 2000,
) -> dict:
    """
    Pack ``source_data`` so that files appear as ``data\\...`` inside the GRF.
    ``source_data`` itself should be the folder named ``data`` (or contain the
    relative tree that should sit under ``data\\``).
    """
    source_data = Path(source_data)
    if not source_data.is_dir():
        raise FileNotFoundError(source_data)

    out_grf = Path(out_grf)
    out_grf.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_grf.with_suffix(out_grf.suffix + ".partial")
    if tmp.exists():
        tmp.unlink()

    entries: List[Tuple[bytes, int, int, int, int]] = []
    # (name_bytes, compressed_size, archived_size, real_size, offset)

    t0 = time.time()
    file_count = 0
    bytes_in = 0
    bytes_out = 0

    with open(tmp, "wb") as f:
        f.write(b"\x00" * HEADER_LEN)
        data_base = HEADER_LEN

        for abs_path, parts in iter_files(source_data):
            # Always prefix with data\
            name = encode_grf_path(["data", *parts])
            try:
                raw = abs_path.read_bytes()
            except OSError as e:
                print(f"[skip] {abs_path}: {e}", file=sys.stderr)
                continue

            compressed = zlib.compress(raw, compress_level)
            # Match common unencrypted GRF: archived == compressed
            offset = f.tell() - data_base
            f.write(compressed)

            entries.append((name, len(compressed), len(compressed), len(raw), offset))
            file_count += 1
            bytes_in += len(raw)
            bytes_out += len(compressed)

            if progress_every and file_count % progress_every == 0:
                elapsed = max(time.time() - t0, 0.001)
                print(
                    f"  ... {file_count} files, "
                    f"in={bytes_in/1e9:.2f}GB out={bytes_out/1e9:.2f}GB "
                    f"({bytes_in/elapsed/1e6:.1f} MB/s)",
                    flush=True,
                )

        # Build file table
        table = bytearray()
        for name, cs, arch, real, off in entries:
            table += name + b"\x00"
            table += struct.pack("<III", cs, arch, real)
            table += struct.pack("<B", FILE_FLAG)
            table += struct.pack("<I", off)

        table_raw = bytes(table)
        table_z = zlib.compress(table_raw, 9)
        table_offset = f.tell() - data_base
        f.write(struct.pack("<II", len(table_z), len(table_raw)))
        f.write(table_z)

        # Header
        # encryption flag: allow encrypted files (00..0E), common Gravity style
        enc_flag = bytes(range(15))
        seed = 0
        encoded_count = file_count + 7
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

    elapsed = max(time.time() - t0, 0.001)
    info = {
        "files": file_count,
        "bytes_in": bytes_in,
        "bytes_out": bytes_out,
        "grf_size": out_grf.stat().st_size,
        "seconds": elapsed,
        "path": str(out_grf),
    }
    print(
        f"OK {out_grf.name}: {file_count} files, "
        f"grf={info['grf_size']/1e9:.2f}GB in {elapsed:.1f}s",
        flush=True,
    )
    return info


def pack_units(
    units: List[Tuple[Path, str]],
    out_grf: Path,
    compress_level: int = 1,
    progress_every: int = 2000,
) -> dict:
    """
    Pack multiple source directories into one GRF without junction staging.

    units: list of (absolute_source_dir, relative_under_data)
           e.g. (Path(r'D:\\rogrf\\data\\sprite\\악세'), 'sprite\\악세')
           Files become data\\sprite\\악세\\...
    """
    out_grf = Path(out_grf)
    out_grf.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_grf.with_suffix(out_grf.suffix + ".partial")
    if tmp.exists():
        tmp.unlink()

    entries: List[Tuple[bytes, int, int, int, int]] = []
    t0 = time.time()
    file_count = 0
    bytes_in = 0
    bytes_out = 0

    with open(tmp, "wb") as f:
        f.write(b"\x00" * HEADER_LEN)
        data_base = HEADER_LEN

        for src, rel in units:
            src = Path(src)
            rel = rel.replace("/", "\\").strip("\\")
            rel_parts = rel.split("\\") if rel else []
            if not src.is_dir():
                print(f"[missing] {src}", file=sys.stderr)
                continue
            for abs_path, parts in iter_files(src):
                name = encode_grf_path(["data", *rel_parts, *parts])
                try:
                    raw = abs_path.read_bytes()
                except OSError as e:
                    print(f"[skip] {abs_path}: {e}", file=sys.stderr)
                    continue
                compressed = zlib.compress(raw, compress_level)
                offset = f.tell() - data_base
                f.write(compressed)
                entries.append(
                    (name, len(compressed), len(compressed), len(raw), offset)
                )
                file_count += 1
                bytes_in += len(raw)
                bytes_out += len(compressed)
                if progress_every and file_count % progress_every == 0:
                    elapsed = max(time.time() - t0, 0.001)
                    print(
                        f"  ... {file_count} files, "
                        f"in={bytes_in/1e9:.2f}GB out={bytes_out/1e9:.2f}GB "
                        f"({bytes_in/elapsed/1e6:.1f} MB/s)",
                        flush=True,
                    )

        table = bytearray()
        for name, cs, arch, real, off in entries:
            table += name + b"\x00"
            table += struct.pack("<III", cs, arch, real)
            table += struct.pack("<B", FILE_FLAG)
            table += struct.pack("<I", off)

        table_raw = bytes(table)
        table_z = zlib.compress(table_raw, 9)
        table_offset = f.tell() - data_base
        f.write(struct.pack("<II", len(table_z), len(table_raw)))
        f.write(table_z)

        enc_flag = bytes(range(15))
        header = (
            b"Master of Magic"
            + enc_flag
            + struct.pack("<I", table_offset)
            + struct.pack("<II", 0, file_count + 7)
            + struct.pack("<I", 0x200)
        )
        f.seek(0)
        f.write(header)

    if out_grf.exists():
        out_grf.unlink()
    tmp.rename(out_grf)

    elapsed = max(time.time() - t0, 0.001)
    info = {
        "files": file_count,
        "bytes_in": bytes_in,
        "bytes_out": bytes_out,
        "grf_size": out_grf.stat().st_size,
        "seconds": elapsed,
        "path": str(out_grf),
    }
    print(
        f"OK {out_grf.name}: {file_count} files, "
        f"grf={info['grf_size']/1e9:.2f}GB in {elapsed:.1f}s",
        flush=True,
    )
    return info


def pack_file_list(
    files: List[Tuple[Path, str]],
    out_grf: Path,
    compress_level: int = 1,
    progress_every: int = 500,
) -> dict:
    """
    Pack individual files.

    files: list of (absolute_path, relative_under_data)
           e.g. (Path(r'D:\\rogrf\\data\\prontera.gat'), 'prontera.gat')
           → data\\prontera.gat
    """
    out_grf = Path(out_grf)
    out_grf.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_grf.with_suffix(out_grf.suffix + ".partial")
    if tmp.exists():
        tmp.unlink()

    entries: List[Tuple[bytes, int, int, int, int]] = []
    t0 = time.time()
    file_count = 0
    bytes_in = 0
    bytes_out = 0

    with open(tmp, "wb") as f:
        f.write(b"\x00" * HEADER_LEN)
        data_base = HEADER_LEN

        for abs_path, rel in files:
            abs_path = Path(abs_path)
            rel = rel.replace("/", "\\").strip("\\")
            rel_parts = rel.split("\\") if rel else [abs_path.name]
            name = encode_grf_path(["data", *rel_parts])
            try:
                raw = abs_path.read_bytes()
            except OSError as e:
                print(f"[skip] {abs_path}: {e}", file=sys.stderr)
                continue
            compressed = zlib.compress(raw, compress_level)
            offset = f.tell() - data_base
            f.write(compressed)
            entries.append(
                (name, len(compressed), len(compressed), len(raw), offset)
            )
            file_count += 1
            bytes_in += len(raw)
            bytes_out += len(compressed)
            if progress_every and file_count % progress_every == 0:
                elapsed = max(time.time() - t0, 0.001)
                print(
                    f"  ... {file_count} files, "
                    f"in={bytes_in/1e9:.2f}GB out={bytes_out/1e9:.2f}GB "
                    f"({bytes_in/elapsed/1e6:.1f} MB/s)",
                    flush=True,
                )

        table = bytearray()
        for name, cs, arch, real, off in entries:
            table += name + b"\x00"
            table += struct.pack("<III", cs, arch, real)
            table += struct.pack("<B", FILE_FLAG)
            table += struct.pack("<I", off)

        table_raw = bytes(table)
        table_z = zlib.compress(table_raw, 9)
        table_offset = f.tell() - data_base
        f.write(struct.pack("<II", len(table_z), len(table_raw)))
        f.write(table_z)

        header = (
            b"Master of Magic"
            + bytes(range(15))
            + struct.pack("<I", table_offset)
            + struct.pack("<II", 0, file_count + 7)
            + struct.pack("<I", 0x200)
        )
        f.seek(0)
        f.write(header)

    if out_grf.exists():
        out_grf.unlink()
    tmp.rename(out_grf)

    elapsed = max(time.time() - t0, 0.001)
    info = {
        "files": file_count,
        "bytes_in": bytes_in,
        "bytes_out": bytes_out,
        "grf_size": out_grf.stat().st_size,
        "seconds": elapsed,
        "path": str(out_grf),
    }
    print(
        f"OK {out_grf.name}: {file_count} files, "
        f"grf={info['grf_size']/1e9:.2f}GB in {elapsed:.1f}s",
        flush=True,
    )
    return info


def main() -> int:
    ap = argparse.ArgumentParser(description="Pack folder into RO GRF 0x200")
    ap.add_argument("source", help="Source 'data' folder (contents become data\\...)")
    ap.add_argument("output", help="Output .grf path")
    ap.add_argument("--level", type=int, default=1, help="zlib level 0-9 (default 1)")
    ap.add_argument("--progress", type=int, default=2000)
    args = ap.parse_args()
    pack_directory(Path(args.source), Path(args.output), args.level, args.progress)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
