# -*- coding: utf-8 -*-
"""
檢查／補齊自創 ASCII 道具圖（三套資料夾名）。

用法：
  python updater/check_custom_item_icons.py           # 只檢查
  python updater/check_custom_item_icons.py --fix     # 缺檔則從既有來源複製到正確路徑
  python updater/check_custom_item_icons.py --list    # 列出 iteminfo 內 ASCII resource

桌面 UI 名必須用 Windows MultiByteToWideChar(950)，不可用 Python decode('cp950')。
"""
from __future__ import annotations

import argparse
import ctypes
import re
import shutil
import sys
from pathlib import Path

KERNEL32 = ctypes.windll.kernel32


def win_cp950(raw: bytes) -> str:
    n = KERNEL32.MultiByteToWideChar(950, 0, raw, len(raw), None, 0)
    buf = ctypes.create_unicode_buffer(n)
    KERNEL32.MultiByteToWideChar(950, 0, raw, len(raw), buf, n)
    return buf.value


def folder_trio(hangul: str) -> dict[str, str]:
    raw = hangul.encode("cp949")
    return {
        "unicode": hangul,
        "desktop": win_cp950(raw),
        "web": raw.decode("latin-1"),
        "py_cp950_WRONG": raw.decode("cp950"),  # 僅供對照，勿當桌面路徑
    }


UI = folder_trio("유저인터페이스")
ITEM = folder_trio("아이템")

ROOTS = {
    "freero": Path(r"C:\Users\adi\Desktop\自由仙境"),
    "patch": Path(r"C:\xampp\htdocs\patch"),
    "rogrf": Path(r"D:\rogrf"),
}

# 已知自創 ASCII（iteminfo 掃描失敗時的保底清單）
KNOWN_ASCII = [
    "rift_39012",
    "rift_39020",
    *[f"rift_{i}" for i in range(39032, 39071)],
    "rift_39082",
    "rift_39090",
    "rift_39091",
    *[f"rift_{i}" for i in range(39100, 39111)],
    *[f"rift_{i}" for i in range(39111, 39116)],
    "rift_39116",
    "rift_39117",
    "rift_39118",
    *[f"forbid_{i}" for i in range(39161, 39167)],
]


def scan_ascii_resources(iteminfo: Path) -> list[str]:
    """從 iteminfo 抽出純 ASCII 的 identifiedResourceName。"""
    if not iteminfo.exists():
        return []
    text = iteminfo.read_bytes().decode("latin-1")
    names = set(re.findall(r'identifiedResourceName\s*=\s*"([A-Za-z0-9_\-]+)"', text))
    # 排除明顯官方常見英文（極少）；本服自創以 rift_ 為主
    return sorted(
        n
        for n in names
        if n.startswith("rift_")
        or n.startswith("custom_")
        or n.startswith("forbid_")
        or n.startswith("fr_passive_")
        or n.startswith("fr_kill_")
    )


def required_rel_paths(res: str) -> list[tuple[str, str]]:
    """回傳 (標籤, 相對路徑) 清單。"""
    out: list[tuple[str, str]] = []
    for label, name in (
        ("UI-unicode", UI["unicode"]),
        ("UI-desktop", UI["desktop"]),
        ("UI-web", UI["web"]),
    ):
        out.append((f"{label}/item", f"data/texture/{name}/item/{res}.bmp"))
        out.append((f"{label}/collection", f"data/texture/{name}/collection/{res}.bmp"))
    for label, name in (
        ("SPR-unicode", ITEM["unicode"]),
        ("SPR-desktop", ITEM["desktop"]),
        ("SPR-web", ITEM["web"]),
    ):
        out.append((f"{label}/spr", f"data/sprite/{name}/{res}.spr"))
        out.append((f"{label}/act", f"data/sprite/{name}/{res}.act"))
    return out


def find_source(res: str, kind: str) -> Path | None:
    """kind: item_bmp | collection_bmp | spr | act"""
    candidates: list[Path] = []
    for root in ROOTS.values():
        if kind == "item_bmp":
            for name in (UI["desktop"], UI["unicode"], UI["web"], UI["py_cp950_WRONG"]):
                candidates.append(root / "data" / "texture" / name / "item" / f"{res}.bmp")
        elif kind == "collection_bmp":
            for name in (UI["desktop"], UI["unicode"], UI["web"], UI["py_cp950_WRONG"]):
                candidates.append(root / "data" / "texture" / name / "collection" / f"{res}.bmp")
        elif kind == "spr":
            for name in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
                candidates.append(root / "data" / "sprite" / name / f"{res}.spr")
        elif kind == "act":
            for name in (ITEM["desktop"], ITEM["unicode"], ITEM["web"]):
                candidates.append(root / "data" / "sprite" / name / f"{res}.act")
    for p in candidates:
        if p.exists() and p.stat().st_size > 0:
            return p
    return None


def ensure_copy(src: Path, dst: Path) -> bool:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size == src.stat().st_size:
        if dst.read_bytes() == src.read_bytes():
            return False
    shutil.copy2(src, dst)
    return True


def createfile_a_ok(root: Path, res: str) -> bool:
    """模擬 freero：用 CP949 bytes 經 CreateFileA 開背包圖。"""
    import os

    raw_ui = "유저인터페이스".encode("cp949")
    path = b"data\\texture\\" + raw_ui + b"\\item\\" + res.encode("ascii") + b".bmp"
    old = os.getcwd()
    try:
        os.chdir(root)
        h = KERNEL32.CreateFileA(path, 0x80000000, 1, None, 3, 0, None)
        ok = int(h) not in (-1, 0xFFFFFFFFFFFFFFFF)
        if ok:
            KERNEL32.CloseHandle(h)
        return ok
    finally:
        os.chdir(old)


def main() -> int:
    ap = argparse.ArgumentParser(description="檢查自創道具三套圖示路徑")
    ap.add_argument("--fix", action="store_true", help="缺檔時從既有來源複製補齊")
    ap.add_argument("--list", action="store_true", help="只列出 ASCII resource")
    args = ap.parse_args()

    print("=== 資料夾名對照 ===")
    print("UI unicode :", UI["unicode"])
    print("UI desktop :", repr(UI["desktop"]), "(Windows MultiByteToWideChar) ← freero 必用")
    print("UI py錯誤  :", repr(UI["py_cp950_WRONG"]), "(Python decode cp950，桌面勿用)")
    print("UI web     :", UI["web"])
    print("ITEM desktop==py?", ITEM["desktop"] == ITEM["py_cp950_WRONG"], ITEM["desktop"])
    print()

    iteminfo = ROOTS["freero"] / "System" / "iteminfo_sak.lub"
    resources = scan_ascii_resources(iteminfo) or KNOWN_ASCII
    if args.list:
        for r in resources:
            print(r)
        return 0

    print(f"ASCII resources: {len(resources)}")
    missing_rows: list[str] = []
    critical_rows: list[str] = []
    fixed = 0

    def is_critical(root_label: str, rel: str) -> bool:
        # freero 必讀：Windows UI + desktop SPR；patch/rogrf 三套都要
        if root_label in ("patch", "rogrf"):
            return True
        if root_label == "freero":
            if UI["desktop"] in rel or ITEM["desktop"] in rel or UI["unicode"] in rel or ITEM["unicode"] in rel:
                return True
        return False

    for res in resources:
        for root_label, root in ROOTS.items():
            if not root.exists():
                missing_rows.append(f"{res}\t{root_label}\tROOT_MISSING")
                critical_rows.append(f"{res}\t{root_label}\tROOT_MISSING")
                continue
            for tag, rel in required_rel_paths(res):
                path = root.joinpath(*rel.split("/"))
                if path.exists():
                    continue
                if "/item/" in rel:
                    k = "item_bmp"
                elif "/collection/" in rel:
                    k = "collection_bmp"
                elif rel.endswith(".spr"):
                    k = "spr"
                else:
                    k = "act"
                src = find_source(res, k)
                sev = "CRITICAL" if is_critical(root_label, rel) else "OPTIONAL"
                if args.fix and src is not None:
                    if ensure_copy(src, path):
                        fixed += 1
                        missing_rows.append(f"{res}\t{root_label}\tFIXED-{sev}\t{rel}")
                    continue
                missing_rows.append(f"{res}\t{root_label}\tMISSING-{sev}\t{rel}")
                if sev == "CRITICAL":
                    critical_rows.append(f"{res}\t{root_label}\t{rel}")

    print("\n=== freero CreateFileA（桌面能否真的打開）===")
    samples = ["rift_39033", "rift_39020", "rift_39032", "rift_39045", "rift_39070"]
    for res in samples:
        if res not in resources:
            continue
        ok = createfile_a_ok(ROOTS["freero"], res)
        print(f"  {res}.bmp CreateFileA:", "OK" if ok else "FAIL ← 桌面會彈 Resource File Loading fail")

    print("\n=== freero 關鍵路徑摘要（UI-desktop / SPR-desktop）===")
    bad = 0
    for res in resources:
        item_bmp = ROOTS["freero"].joinpath("data", "texture", UI["desktop"], "item", f"{res}.bmp")
        col_bmp = ROOTS["freero"].joinpath("data", "texture", UI["desktop"], "collection", f"{res}.bmp")
        spr = ROOTS["freero"].joinpath("data", "sprite", ITEM["desktop"], f"{res}.spr")
        act = ROOTS["freero"].joinpath("data", "sprite", ITEM["desktop"], f"{res}.act")
        flags = [
            ("item", item_bmp.exists()),
            ("collection", col_bmp.exists()),
            ("spr", spr.exists()),
            ("act", act.exists()),
        ]
        if not all(f[1] for f in flags):
            bad += 1
            print(res, " ".join(f"{n}={'Y' if ok else 'N'}" for n, ok in flags))
    if bad == 0:
        print(f"全部 {len(resources)} 個 resource 在 freero 桌面路徑齊備")
    else:
        print(f"freero 桌面路徑缺檔 resource 數: {bad}/{len(resources)}")

    miss_crit = [r for r in missing_rows if "MISSING-CRITICAL" in r]
    miss_opt = [r for r in missing_rows if "MISSING-OPTIONAL" in r]
    print(f"\nCRITICAL 缺檔: {len(miss_crit)}  OPTIONAL 缺檔: {len(miss_opt)}  本次複製: {fixed}")
    if miss_crit:
        print("--- CRITICAL（會導致桌面報錯或網頁缺圖）---")
        for line in miss_crit[:40]:
            print(line)
    if miss_opt:
        print("--- OPTIONAL（freero 的 Latin-1 複本，桌面不讀）---")
        for line in miss_opt[:10]:
            print(line)
        if len(miss_opt) > 10:
            print(f"... 另有 {len(miss_opt) - 10} 行")

    wrong = ROOTS["freero"] / "data" / "texture" / UI["py_cp950_WRONG"]
    right = ROOTS["freero"] / "data" / "texture" / UI["desktop"]
    print("\n=== 錯誤む資料夾 vs 正確 U+F6F4 ===")
    print("錯誤(む)存在:", wrong.exists())
    print("正確存在    :", right.exists())
    if wrong.exists() and not right.exists():
        print("危險: 只有む、沒有 U+F6F4 → 請跑 --fix")
    elif wrong.exists() and right.exists():
        print("む可當備份；新增圖必須寫入正確 U+F6F4 資料夾")

    return 1 if miss_crit else 0


if __name__ == "__main__":
    sys.exit(main())
