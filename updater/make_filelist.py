#!/usr/bin/env python3
"""
伺服器端工具 - 生成更新清單
Server-side tool to generate version.txt and filelist.txt

用法:
  python make_filelist.py <patch_dir> [version_number]

說明:
  1. 將要更新的檔案放到一個目錄中（保持相對路徑結構）
  2. 執行此工具，它會計算每個檔案的 MD5 和大小
  3. 生成 filelist.txt 和 version.txt
  4. 將整個目錄上傳到你的 HTTP 伺服器

範例:
  python make_filelist.py C:/patch_server 5
"""

import os
import sys
import hashlib


def md5_file(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def main():
    DEFAULT_PATCH_DIR = "C:/xampp/htdocs/patch"
    patch_dir = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_PATCH_DIR
    version = sys.argv[2] if len(sys.argv) > 2 else None

    if not os.path.isdir(patch_dir):
        print(f"錯誤: 目錄不存在: {patch_dir}")
        sys.exit(1)

    # Collect all files
    files = []
    for root, dirs, filenames in os.walk(patch_dir):
        for fname in filenames:
            if fname in ('filelist.txt', 'version.txt', 'make_filelist.py'):
                continue
            # dgVoodoo2：部分玩家電腦不相容，任何目錄一律不發布
            if fname.lower() in ('ddraw.dll', 'd3dimm.dll', 'dgvoodoo.conf'):
                continue
            full_path = os.path.join(root, fname)
            rel_path = os.path.relpath(full_path, patch_dir)
            rel_path_unix = rel_path.replace(os.sep, '/')
            md5 = md5_file(full_path)
            size = os.path.getsize(full_path)
            files.append((rel_path_unix, md5, size))

    files.sort(key=lambda x: x[0])

    # Write filelist.txt
    filelist_path = os.path.join(patch_dir, 'filelist.txt')
    with open(filelist_path, 'w', encoding='utf-8') as f:
        f.write("# 自由仙境更新檔案清單\n")
        f.write("# 格式: relative_path|md5|size\n")
        f.write(f"# 檔案數量: {len(files)}\n\n")
        for rel_path, md5, size in files:
            f.write(f"{rel_path}|{md5}|{size}\n")

    print(f"已生成 filelist.txt ({len(files)} 個檔案)")

    # Write or update version.txt
    version_path = os.path.join(patch_dir, 'version.txt')
    if version:
        with open(version_path, 'w', encoding='utf-8') as f:
            f.write(version.strip())
        print(f"已設定版本號: {version}")
    else:
        # Auto-increment version
        current = '0'
        if os.path.isfile(version_path):
            with open(version_path, 'r', encoding='utf-8') as f:
                current = f.read().strip()
        try:
            new_ver = int(current) + 1
        except ValueError:
            new_ver = 1
        with open(version_path, 'w', encoding='utf-8') as f:
            f.write(str(new_ver))
        print(f"版本號自動遞增: {current} -> {new_ver}")

    print(f"\n下一步: 將 {patch_dir} 整個目錄上傳到你的 HTTP 伺服器")
    print(f"確保 updater_config.ini 中的 ServerURL 指向這個目錄的 URL")


if __name__ == '__main__':
    main()
