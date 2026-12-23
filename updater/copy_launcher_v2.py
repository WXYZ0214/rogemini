#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打包後複製 自由仙境更新登入器_v2.exe → 自由仙境 與 htdocs/patch（不跑發布）。"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
CLIENT = Path(r"C:\Users\adi\Desktop\自由仙境") / "自由仙境更新登入器_v2.exe"
PATCH = Path(r"C:\xampp\htdocs\patch") / "自由仙境更新登入器_v2.exe"


def main() -> int:
    matches = list(DIST.glob("*_v2.exe"))
    if not matches:
        print(f"找不到產出: {DIST}/*_v2.exe", file=sys.stderr)
        return 1
    src = matches[0]
    CLIENT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, CLIENT)
    print(f"CLIENT OK: {CLIENT} ({CLIENT.stat().st_size} bytes)")
    if PATCH.parent.is_dir():
        shutil.copy2(src, PATCH)
        print(f"PATCH OK: {PATCH} （尚未跑發布腳本）")
    else:
        print("警告: 無 C:\\xampp\\htdocs\\patch\\ ，略過")
    print("測試 OK 後請主人下令「發布」再跑 發布客戶端更新.bat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
