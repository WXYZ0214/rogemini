#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""打包 v3 後：算 MD5、產生 dist\\launcher_v3.json 範本、Windows Defender 掃描。不複製到 patch、不發布。"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
EXE_NAME = "自由仙境更新登入器_v3.exe"


def md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def find_mpcmdrun() -> str | None:
    cands = sorted(glob.glob(r"C:\ProgramData\Microsoft\Windows Defender\Platform\*\MpCmdRun.exe"))
    if cands:
        return cands[-1]
    p = r"C:\Program Files\Windows Defender\MpCmdRun.exe"
    return p if os.path.isfile(p) else None


def main() -> int:
    exe = DIST / EXE_NAME
    if not exe.is_file():
        print(f"[ERROR] missing {exe}", file=sys.stderr)
        return 1
    src = (ROOT / "updater_v3.py").read_text(encoding="utf-8")
    version = re.search(r'^APP_VERSION\s*=\s*"([0-9.]+)"', src, re.M).group(1)
    digest = md5(exe)
    size = exe.stat().st_size
    print(f"EXE  : {exe}")
    print(f"VER  : {version}")
    print(f"MD5  : {digest}")
    print(f"SIZE : {size}")
    info = {
        "version": version,
        "file": f"launcher_v3/自由仙境更新登入器_v3_{version}.exe",
        "md5": digest.lower(),
        "size": size,
    }
    sample = DIST / "launcher_v3.json"
    sample.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"JSON : {sample}（範本；發布時才放到 patch）")

    if "--no-scan" in sys.argv:
        return 0
    mp = find_mpcmdrun()
    if not mp:
        print("[WARN] MpCmdRun.exe not found, skip Defender scan")
        return 0
    print(f"Defender scan: {mp}")
    r = subprocess.run([mp, "-Scan", "-ScanType", "3", "-File", str(exe), "-DisableRemediation"],
                       capture_output=True, text=True, errors="replace")
    print(r.stdout.strip())
    if r.returncode == 0:
        print("Defender: 無威脅")
    elif r.returncode == 2:
        print("[WARN] Defender 回報威脅（誤報？）請勿發布，先查明")
        return 2
    else:
        print(f"[WARN] Defender 結束碼 {r.returncode}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
