#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
將 XAMPP patch 內「玩家需要的增量檔」同步至桌面更新清單與 D:\\rogrf。

重點：filelist.txt 只列精簡更新集（數百～數千檔），不再把整包 ~15 萬 sprite 塞進清單，
避免玩家每次更新被當成「缺 14 萬檔」整包下載。

用法：
  python 發布客戶端更新.py
  python 發布客戶端更新.py --rebuild-slim   # 強制重寫精簡 filelist 並升版
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path


PATCH_DIR = Path(r"C:\xampp\htdocs\patch")
WEB_DIR = Path(r"D:\rogrf")
MANIFEST_NAME = "filelist.txt"
MANIFEST_FULL_NAME = "filelist_full_archive.txt"  # 可選備份，不給更新器使用
VERSION_NAME = "version.txt"
# 本機客戶端（安裝包來源）的更新器本地版本檔；發布升版後一起對齊，本身不可發給玩家
LOCAL_CLIENT_DIR = Path(r"C:\Users\adi\Desktop\自由仙境")
LOCAL_VERSION_NAME = "local_version.txt"
# 本機保護 ROWEB 網頁資料夾用的標記檔：只屬於 adi 本機，玩家端（filelist／rogrf／安裝包）禁止出現
KEEP_WEB_SPRITES_FLAG = "KEEP_WEB_SPRITES.flag"

EXCLUDED_NAMES = {
    MANIFEST_NAME.lower(),
    MANIFEST_FULL_NAME.lower(),
    VERSION_NAME.lower(),
    LOCAL_VERSION_NAME.lower(),
    "make_filelist.py",
    "patch_include.txt",
    # dgVoodoo2：部分玩家電腦不相容，任何目錄一律不發布（僅 adi 本機用）
    "ddraw.dll",
    "d3dimm.dll",
    "dgvoodoo.conf",
    # 本機保護 ROWEB 網頁資料夾用的標記檔（CleanWebSprites.bat 見到就拒刪），不可發給玩家
    KEEP_WEB_SPRITES_FLAG.lower(),
}
EXCLUDED_MARKERS = (
    ".bak",
    ".backup_",
    ".disk_bak",
)

# 玩家更新清單白名單（相對 patch 根目錄，/ 分隔）
# data/sprite 預設不進清單；只收自創關鍵字與說明／lua／貼圖等。
ALWAYS_INCLUDE_PREFIXES = (
    "System/",
    "SystemEN/",
    "data/luafiles514/",
    "data/simplemsg/",
    "data/system/",
    "data/texture/",
    # changebase 4 轉檢視用頭身對位（缺檔會 0xc0000005）
    "data/imf/",
    "data/IMF/",
)
ALWAYS_INCLUDE_FILES = {
    "DATA.INI",
    # 2026-12-22：free.grf＋Pattle.grf＋freero_locale.grf（獨有檔）合併為 freero_mix.grf（DATA.INI key 2）；
    # free.grf／freero_locale.grf 不再列入（玩家端由 DeleteList_v3.txt 刪）
    "freero_mix.grf",
    # DATA.INI key 1：官方補缺（新地圖＋特效＋原 custom_sets_look.grf 內容）
    # custom_sets_look／voodoo／voodoo2／bloodlust／money_taste 已不在 DATA.INI，2026-12-21 v353 起不列入
    "freero_official.grf",
    "patch_allow.txt",
    # 新登入器 v2（增量可下發；啟動後會刪舊 自由仙境更新登入器.exe／updater.exe）
    "自由仙境更新登入器_v2.exe",
    # 登入器 v3（2026-12-21 v354；v2 保留、內容不可變；v3 新版走 launcher_v3.json 自我更新，見 updater-launcher.mdc）
    "自由仙境更新登入器_v3.exe",
    # 客戶端瘦身（2026-10-11）：補齊網頁 Latin-1 資料夾外觀的 GRF＋玩家手動清理工具
    "freero_ext.grf",
    "CleanWebSprites.bat",
    "DeleteList.txt",
    # 神射手狼技（官方워그外觀 GRF＋freero 原生狼 job-gate 補丁）
    "freero_wug.grf",
    "freero.exe",
    # 2025-07-16 Ragexe 必備執行期 DLL（含 32-bit dbghelp.dll 覆蓋舊版 163KB stub，避免 SymFromAddr 缺失）
    "BaseSDK.dll",
    "IAPSDK.dll",
    "WebView2Loader.dll",
    "dbghelp.dll",
}
# 桌面 filelist 一律不列：網頁 Latin-1 名 data/sprite/로브、악세사리（桌面 freero 讀不到，
# 內容已在 freero_ext.grf）。只是不列入清單，patch／rogrf／本機實體檔照留給 ROWEB。
WEB_ONLY_SPRITE_DIRS = (
    "\u00b7\u00ce\u00ba\u00ea",  # ·Îºê
    "\u00be\u00c7\u00bc\u00bc\u00bb\u00e7\u00b8\u00ae",  # ¾Ç¼¼»ç¸®
)
# filelist 最後才列（更新器依清單順序下載：GRF 下完才換 DATA.INI）
MANIFEST_LAST_FILES = ("data.ini",)
# data/ 根目錄散檔（地圖表、自訂 gat 等）
DATA_ROOT_ALLOWED_SUFFIXES = (
    ".txt",
    ".csv",
    ".xml",
    ".gat",
    ".gnd",
    ".rsw",
    ".grf",
)
# sprite 僅這些關鍵字（路徑任一處符合即可）
SPRITE_INCLUDE_MARKERS = (
    "C_First_Guild_Glory",
    "C_Bloodlust_Coat",
    "c_bloodlust_coat",
    "rift_",
    "/rift_",
    # 上古禁咒 39161～39166 掉落 spr／act
    "forbid_3916",
    # 11 招被動技能書 39192～39202 掉落 spr／act
    "fr_passive_",
    # 47 招職業自創技能書 39203～39249 掉落 spr／act（fr_<skill>_book）
    "fr_",
    # 嗜血 changebase 身體（Lord Knight 調色覆寫 dragon_knight 檢視）
    "/¸öÅë/",
    "dragon_knight_³²",
    "dragon_knight_¿©",
    "inquisitor_³²",
    "inquisitor_¿©",
    # 金錢的味道 changebase 身體（Whitesmith 調色覆寫 meister 檢視）
    "meister_³²",
    "meister_¿©",
    "biolo_³²",
    "biolo_¿©",
    # 巫毒 changebase 身體（Arch Bishop 調色 → JOB_SOUL_ASCETIC／soul_ascetic；非 cardinal）
    "soul_ascetic_³²",
    "soul_ascetic_¿©",
    # 還原官方 cardinal（遷離巫毒槽後一併發，避免玩家殘留舊紫衣）
    "cardinal_³²",
    "cardinal_¿©",
    # 金錢／巫毒頭飾精靈
    "money_taste_hat",
    "Money_Taste_Hat",
    "voodoo_hat",
    "Voodoo_Hat",
    "_C_18y_Hat_TW",
    "_c_18y_hat_tw",
    "Bloodlust_Hat",
    "bloodlust_hat",
    "_2830.",
    "_2831.",
    "_2832.",
    # 選角崩潰：View2150 貓腳印／robe98 巨型白兔（CP950 ACP 路徑）
    "cat_footprints",
    "Cat_Footprints",
    "_2150.",
    "C_Giant_White_Rabbit",
    "c_giant_white_rabbit",
    "Giant_White_Rabbit",
    # 18742 Costume Moon and Stars（View 881 / _MOON_STAR_DECO）
    "moon_star_deco",
    "MOON_STAR_DECO",
    "_881.",
    "´Þ°úº°ÀÇÀå½Ä",  # KRO 檔名 달과별의장식（latin-1）
    # 18744 Costume World Star／超級明星（View 883 / _SUPERSTAR_DECO）
    "superstar_deco",
    "SUPERSTAR_DECO",
)


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def warn_keep_flag(location: str) -> None:
    message = (
        f"[警告] 發現 {KEEP_WEB_SPRITES_FLAG}（只屬於 adi 本機，玩家端禁止）："
        f"{location} → 已排除，不列入 filelist、不同步 rogrf；請手動移除"
    )
    try:
        print(message)
    except UnicodeEncodeError:
        print(message.encode("utf-8", errors="backslashreplace").decode("ascii", errors="ignore"))


def should_ignore_name(path: Path) -> bool:
    name = path.name.lower()
    if name in EXCLUDED_NAMES:
        return True
    return any(marker in name for marker in EXCLUDED_MARKERS)


def load_extra_includes() -> list[str]:
    """可選：patch/patch_include.txt 每行一個相對路徑前綴或完整路徑。"""
    path = PATCH_DIR / "patch_include.txt"
    if not path.is_file():
        return []
    lines: list[str] = []
    for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw.strip().replace("\\", "/")
        if not line or line.startswith("#"):
            continue
        lines.append(line)
    return lines


def is_slim_update_path(relative: str, extra_includes: list[str]) -> bool:
    rel = relative.replace("\\", "/")

    parts = rel.split("/")
    if (
        len(parts) >= 4
        and parts[0].lower() == "data"
        and parts[1].lower() == "sprite"
        and parts[2].casefold() in {name.casefold() for name in WEB_ONLY_SPRITE_DIRS}
    ):
        return False

    for prefix in ALWAYS_INCLUDE_PREFIXES:
        if rel.startswith(prefix):
            return True

    if rel in ALWAYS_INCLUDE_FILES:
        return True

    # data/ 底下只有一層檔名（非子目錄）
    if rel.startswith("data/") and rel.count("/") == 1:
        lower = rel.lower()
        if any(lower.endswith(suf) for suf in DATA_ROOT_ALLOWED_SUFFIXES):
            return True

    # 自創／指定 sprite
    if rel.startswith("data/sprite/"):
        for marker in SPRITE_INCLUDE_MARKERS:
            if marker in rel:
                return True
        name = rel.rsplit("/", 1)[-1]
        if name.lower().startswith("rift_"):
            return True

    for rule in extra_includes:
        if rel == rule or rel.startswith(rule.rstrip("/") + "/") or rule in rel:
            return True

    return False


def scan_patch_slim() -> dict[str, tuple[str, int, Path]]:
    extra = load_extra_includes()
    records: dict[str, tuple[str, int, Path]] = {}
    skipped = 0
    for root, dirs, files in os.walk(PATCH_DIR):
        # 不進備份目錄
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        dirs.sort()
        files.sort()
        for filename in files:
            full_path = Path(root) / filename
            if filename.lower() == KEEP_WEB_SPRITES_FLAG.lower():
                warn_keep_flag(full_path.relative_to(PATCH_DIR).as_posix())
                continue
            if should_ignore_name(full_path):
                continue
            relative = full_path.relative_to(PATCH_DIR).as_posix()
            if not is_slim_update_path(relative, extra):
                skipped += 1
                continue
            records[relative] = (md5_file(full_path), full_path.stat().st_size, full_path)
    print(f"精簡清單：{len(records)} 檔（略過非更新集 {skipped} 檔，不寫入 filelist）")
    return records


def read_manifest(path: Path) -> dict[str, tuple[str, int]]:
    records: dict[str, tuple[str, int]] = {}
    if not path.exists():
        return records
    with path.open("r", encoding="utf-8-sig", errors="replace") as file:
        for raw_line in file:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("|")
            if len(parts) != 3:
                continue
            try:
                records[parts[0].replace("\\", "/")] = (parts[1].lower(), int(parts[2]))
            except ValueError:
                continue
    return records


def write_manifest(path: Path, records: dict[str, tuple[str, int]], title: str) -> None:
    temp_path = path.with_suffix(path.suffix + ".tmp")
    with temp_path.open("w", encoding="utf-8", newline="\n") as file:
        file.write(f"# {title}\n")
        file.write("# 精簡增量清單：玩家只下載「本地缺少或 MD5 不同」的檔\n")
        file.write("# 格式: relative_path|md5|size\n")
        file.write(f"# 檔案數量: {len(records)}\n\n")
        for relative in sorted(
            records, key=lambda rel: (rel.lower() in MANIFEST_LAST_FILES, rel.lower())
        ):
            digest, size = records[relative]
            file.write(f"{relative}|{digest}|{size}\n")
    temp_path.replace(path)


def read_version(path: Path) -> int:
    try:
        return int(path.read_text(encoding="utf-8-sig").strip())
    except (FileNotFoundError, ValueError):
        return 0


def write_version(path: Path, version: int) -> None:
    path.write_text(str(version), encoding="utf-8")


def sync_local_client_version(version: int) -> None:
    """把本機自由仙境的 local_version.txt 寫成伺服器新版本；保留原 BOM／結尾換行，失敗只警告。"""
    path = LOCAL_CLIENT_DIR / LOCAL_VERSION_NAME
    try:
        if not path.is_file():
            print(f"[警告] 找不到本機版本檔，未同步：{path}")
            return
        raw = path.read_bytes()
        bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
        body = raw[len(bom):]
        value = body.rstrip(b"\r\n")
        tail = body[len(value):]
        old = value.strip().decode("ascii", errors="replace")
        path.write_bytes(bom + str(version).encode("ascii") + tail)
        print(f"本機自由仙境 {LOCAL_VERSION_NAME}：{old} → {version}")
    except Exception as error:
        print(f"[警告] 本機版本檔同步失敗（不影響發布）：{error}")


def main() -> int:
    parser = argparse.ArgumentParser(description="發布精簡客戶端更新")
    parser.add_argument(
        "--rebuild-slim",
        action="store_true",
        help="即使內容看似相同也重寫精簡 filelist 並升版（從舊的 15 萬清單切換時用）",
    )
    args = parser.parse_args()

    if not PATCH_DIR.is_dir():
        print(f"[錯誤] 找不到更新來源：{PATCH_DIR}")
        return 1
    if not WEB_DIR.is_dir():
        print(f"[錯誤] 找不到網頁客戶端目錄：{WEB_DIR}")
        return 1

    for base in (PATCH_DIR, WEB_DIR):
        if (base / KEEP_WEB_SPRITES_FLAG).exists():
            warn_keep_flag(str(base / KEEP_WEB_SPRITES_FLAG))

    print("正在掃描精簡更新集（略過大量官方 sprite 散檔）...")
    patch_records = scan_patch_slim()
    old_patch_manifest = read_manifest(PATCH_DIR / MANIFEST_NAME)
    new_patch_manifest = {
        relative: (digest, size)
        for relative, (digest, size, _source) in patch_records.items()
    }
    leaked = [
        rel for rel in new_patch_manifest
        if rel.rsplit("/", 1)[-1].lower() == KEEP_WEB_SPRITES_FLAG.lower()
    ]
    if leaked:
        print(f"[錯誤] {KEEP_WEB_SPRITES_FLAG} 混入更新清單，中止發布（未寫 filelist、未升版）")
        return 1

    # 舊清單若仍是 15 萬檔，強制視為需要切換
    legacy_bloated = len(old_patch_manifest) > 20000
    patch_manifest_changed = old_patch_manifest != new_patch_manifest or args.rebuild_slim or legacy_bloated

    old_web_manifest = read_manifest(WEB_DIR / MANIFEST_NAME)
    # rogrf 的 filelist 也改精簡，避免別處誤用大清單
    new_web_manifest = dict(new_patch_manifest)
    copied: list[str] = []

    for relative, (digest, size, source) in patch_records.items():
        destination = WEB_DIR / Path(relative)
        destination_digest = None
        if destination.is_file() and destination.stat().st_size == size:
            destination_digest = md5_file(destination)

        if destination_digest != digest:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
            copied.append(relative)

    web_manifest_changed = old_web_manifest != new_web_manifest or legacy_bloated or args.rebuild_slim
    changed = patch_manifest_changed or web_manifest_changed or bool(copied)

    if not changed:
        print(f"沒有發現新檔或變更（精簡集 {len(patch_records)} 檔）。")
        print("版本未變更，玩家不會重複下載。")
        return 0

    if legacy_bloated:
        # 備份舊大清單一次，方便回查（不給更新器讀）
        legacy_path = PATCH_DIR / MANIFEST_FULL_NAME
        if (PATCH_DIR / MANIFEST_NAME).is_file() and not legacy_path.is_file():
            shutil.copy2(PATCH_DIR / MANIFEST_NAME, legacy_path)
            print(f"已備份舊大清單 → {legacy_path.name}")

    write_manifest(
        PATCH_DIR / MANIFEST_NAME,
        new_patch_manifest,
        "自由仙境精簡更新清單",
    )
    write_manifest(
        WEB_DIR / MANIFEST_NAME,
        new_web_manifest,
        "自由仙境精簡更新清單",
    )

    old_patch_version = read_version(PATCH_DIR / VERSION_NAME)
    old_web_version = read_version(WEB_DIR / VERSION_NAME)
    new_version = max(old_patch_version, old_web_version) + 1
    write_version(PATCH_DIR / VERSION_NAME, new_version)
    write_version(WEB_DIR / VERSION_NAME, new_version)

    def safe_print(msg: str) -> None:
        try:
            print(msg)
        except UnicodeEncodeError:
            print(msg.encode("utf-8", errors="backslashreplace").decode("ascii", errors="ignore"))

    safe_print(f"已同步 {len(copied)} 個新增／變更檔案到 {WEB_DIR}")
    if len(copied) <= 40:
        for relative in copied:
            safe_print(f"  + {relative}")
    else:
        for relative in copied[:20]:
            safe_print(f"  + {relative}")
        safe_print(f"  ... 另有 {len(copied) - 20} 檔")
    safe_print(f"精簡 filelist：{len(new_patch_manifest)} 檔（不再是十幾萬）")
    safe_print(f"桌面／rogrf 版本 → {new_version}")
    sync_local_client_version(new_version)
    safe_print("玩家更新器只會比對此精簡清單；本地已有且 MD5 相同的檔不會下載。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        try:
            print(f"[錯誤] 發布失敗：{error}")
        except UnicodeEncodeError:
            print("[錯誤] 發布失敗：", str(error).encode("utf-8", errors="backslashreplace"))
        raise SystemExit(1)
