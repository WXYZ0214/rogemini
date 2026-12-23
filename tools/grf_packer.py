#!/usr/bin/env python3
"""
GRF 打包工具 - 將檔案打包成 GRF 0x200 格式
用途: 把更新檔案打包成 .grf 供玩家下載替換

使用方式:
  python tools/grf_packer.py <輸出.grf> <檔案1> [檔案2] ...

範例:
  python tools/grf_packer.py update.grf "C:\\自由仙境\\System\\iteminfo_sak.lub"

說明:
  - 檔案在 GRF 內的路徑會自動根據來源路徑推導
  - 例如 C:\\自由仙境\\System\\iteminfo_sak.lub -> System\\iteminfo_sak.lub
  - 也可用 格式: GRF內路徑=磁碟路徑 來指定

範例 (指定路徑):
  python tools/grf_packer.py update.grf "System\\iteminfo_sak.lub=C:\\自由仙境\\System\\iteminfo_sak.lub"
"""

import struct
import zlib
import os
import sys


def build_grf(files, output_path):
    """
    files: list of (grf_path_bytes, disk_path)
    output_path: output .grf file path
    """
    # Read all files
    file_entries = []
    file_data = b''
    current_pos = 0

    for grf_path, disk_path in files:
        if not os.path.exists(disk_path):
            print(f'ERROR: {disk_path} not found')
            return False

        with open(disk_path, 'rb') as f:
            raw_data = f.read()

        real_size = len(raw_data)
        compressed = zlib.compress(raw_data, 9)
        compressed_size = len(compressed)
        archived_size = compressed_size

        file_entries.append({
            'name': grf_path,
            'compressed_size': compressed_size,
            'archived_size': archived_size,
            'real_size': real_size,
            'flag': 1,
            'position': current_pos,
        })

        file_data += compressed
        current_pos += archived_size
        print(f'  {grf_path.decode("big5", errors="replace")}: {real_size} -> {compressed_size} bytes')

    # Build index data
    index_data = b''
    for entry in file_entries:
        index_data += entry['name'] + b'\x00'
        index_data += struct.pack('<III', entry['compressed_size'], entry['archived_size'], entry['real_size'])
        index_data += struct.pack('<B', entry['flag'])
        index_data += struct.pack('<I', entry['position'])

    index_compressed = zlib.compress(index_data, 9)
    index_compressed_size = len(index_compressed)
    index_real_size = len(index_data)

    index_offset = len(file_data)
    file_count_a = len(file_entries) + 7
    file_count_b = 0

    # Build header (46 bytes)
    header = b'Master of Magic'       # 15 bytes
    header += bytes(15)                # encryption flag (zeros)
    header += struct.pack('<I', index_offset)
    header += struct.pack('<II', file_count_b, file_count_a)
    header += struct.pack('<I', 0x200) # version
    assert len(header) == 46

    # Build index section
    index_section = struct.pack('<II', index_compressed_size, index_real_size)
    index_section += index_compressed

    # Assemble GRF
    grf_data = header + file_data + index_section

    with open(output_path, 'wb') as f:
        f.write(grf_data)

    print(f'\nGRF written: {output_path}')
    print(f'Size: {len(grf_data)} bytes ({len(file_entries)} files)')
    return True


def parse_arg(arg, base_dir):
    """
    Parse argument:
      "C:\path\file.txt" -> auto-derive GRF path from disk path
      "System\file.lub=C:\path\file.lub" -> explicit GRF path
    """
    if '=' in arg:
        grf_path, disk_path = arg.split('=', 1)
        return grf_path.encode('big5'), disk_path
    else:
        # Auto-derive: take everything after the game folder
        disk_path = arg
        # Try to find common base patterns
        norm = disk_path.replace('/', '\\')
        # Look for known folders
        for marker in ['\\System\\', '\\data\\', '\\texture\\', '\\sprite\\', '\\luafiles514\\']:
            idx = norm.lower().find(marker.lower())
            if idx >= 0:
                grf_path = norm[idx+1:]  # skip leading backslash
                return grf_path.encode('big5'), disk_path
        # Fallback: just use filename
        grf_path = os.path.basename(disk_path)
        return grf_path.encode('big5'), disk_path


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(1)

    output_path = sys.argv[1]
    file_args = sys.argv[2:]

    files = []
    for arg in file_args:
        grf_path, disk_path = parse_arg(arg, os.getcwd())
        files.append((grf_path, disk_path))

    print(f'Packing {len(files)} file(s) into {output_path}...')
    success = build_grf(files, output_path)

    if success:
        print('Done!')
    else:
        print('Failed!')
        sys.exit(1)


if __name__ == '__main__':
    main()
