# -*- coding: utf-8 -*-
"""
將「自由仙境」的說明／Lua／Lub 同步到網頁小補丁目錄，並重建 MD5 filelist。

目標目錄：C:\\xampp\\htdocs\\webdata\\
網址：http://freero.duckdns.org/webdata/ 或 http://127.0.0.1/webdata/

用法：
  python 發布網頁說明補丁.py
  python 發布網頁說明補丁.py --dry-run
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import sys
from pathlib import Path

SRC = Path(r"C:\Users\adi\Desktop\自由仙境")
DST = Path(r"C:\xampp\htdocs\webdata")

# dgVoodoo2：部分玩家電腦不相容，任何目錄一律不發布（即使誤加進 MANIFEST）
NEVER_PUBLISH_NAMES = {"ddraw.dll", "d3dimm.dll", "dgvoodoo.conf"}

# 網頁常改、需 MD5 追蹤的清單（無圖檔／無 GRF 大資源）
# 不存在於自由仙境的項目會跳過
MANIFEST = [
    # System 道具／簽到／設定
    "System/iteminfo_sak.lub",
    "System/iteminfo.lub",
    "System/itemInfo_indoor.lub",
    "System/CheckAttendance.lub",
    "System/CheckAttendance_sak.lub",
    "System/achievement_list.lub",
    "System/achievement_list_sak.lub",
    "System/mapInfo_sak.lub",
    "System/OptionInfo.lub",
    "System/OptionInfo.lua",
    "System/PrivateAirplane_sak.lub",
    "System/Towninfo_sak.lub",
    "System/tipbox.lub",
    "System/Tipbox_sak.lub",
    "System/ShadowTable.lub",
    "System/PetEvolutionCln_sak.lub",
    "System/LuaFiles514/MsgString.lub",
    "System/LuaFiles514/OptionInfo.lub",
    # 稱號／付魔／頭飾 AccName 等
    # 殺戮模式／防護狀態列（EFST 1465／1466）
    "data/luafiles514/lua files/stateicon/efstids.lub",
    "data/luafiles514/lua files/stateicon/stateiconinfo.lub",
    "data/luafiles514/lua files/stateicon/stateiconimginfo.lub",
    # 星盤／天賦／破甲感染狀態圖（lub 已引用）
    "data/texture/effect/FR_STAR_PANEL.tga",
    "data/texture/effect/FR_TALENT_PANEL.tga",
    "data/texture/effect/FR_BREAKER_INFECTION.tga",
    "data/luafiles514/lua files/datainfo/enumvar.lub",
    "data/luafiles514/lua files/datainfo/EnumVar.lub",
    "data/luafiles514/lua files/datainfo/addrandomoptionnametable.lub",
    "data/luafiles514/lua files/datainfo/AddRandomOptionNameTable.lub",
    "data/luafiles514/lua files/datainfo/titletable.lub",
    "data/luafiles514/lua files/datainfo/accname.lub",
    "data/luafiles514/lua files/datainfo/AccName.lub",
    "data/luafiles514/lua files/datainfo/accessoryid.lub",
    "data/luafiles514/lua files/datainfo/AccessoryId.lub",
    "data/luafiles514/lua files/datainfo/spriterobename.lub",
    "data/luafiles514/lua files/datainfo/SpriteRobeName.lub",
    "data/luafiles514/lua files/datainfo/spriterobeid.lub",
    "data/luafiles514/lua files/datainfo/SpriteRobeId.lub",
    # 時裝外套透明度（桌面必備；網頁若未實作也不影響）
    "data/luafiles514/lua files/transparentitem/transparentitem.lub",
    "data/luafiles514/lua files/transparentItem/transparentItem.lub",
    "data/luafiles514/lua files/datainfo/jobname.lub",
    "data/luafiles514/lua files/datainfo/jobName.lub",
    "data/luafiles514/lua files/datainfo/npcidentity.lub",
    "data/luafiles514/lua files/datainfo/NPCIdentity.lub",
    "data/luafiles514/lua files/datainfo/petinfo.lub",
    "data/luafiles514/lua files/datainfo/petInfo.lub",
    # 任務 UI nil-guard（缺 QuestInfoList ID 時不崩潰）
    "data/luafiles514/lua files/datainfo/questinfo_f.lub",
    # 拉比升級／嘟嘟卡介面（覆蓋 tro.grf 缺 get_max_need_refine；桌面必備）
    "data/luafiles514/lua files/datainfo/lapineupgradebox.lub",
    "data/luafiles514/lua files/datainfo/lapineddukddakbox.lub",
    # 技能說明／前置（skillinfoz）
    # skilldescript.lua：覆蓋 tro.grf 內壞掉的 bytecode（否則 SKILL_DESCRIPT 為 nil）
    "data/luafiles514/lua files/skillinfoz/SkillDescript.lub",
    "data/luafiles514/lua files/skillinfoz/skilldescript.lua",
    "data/luafiles514/lua files/skillinfoz/SkillInfoList.lub",
    # skillid／skilltreeview：覆蓋 GRF／rogrf 0-byte .lua；JobInherit 補騎乘職→技能樹
    "data/luafiles514/lua files/skillinfoz/SkillID.lub",
    "data/luafiles514/lua files/skillinfoz/skillid.lua",
    "data/luafiles514/lua files/skillinfoz/SkillTreeView.lub",
    "data/luafiles514/lua files/skillinfoz/skilltreeview.lua",
    "data/luafiles514/lua files/skillinfoz/skilltreeview.lub",
    "data/luafiles514/lua files/skillinfoz/SkillTreeView.lua",
    "data/luafiles514/lua files/skillinfoz/skillinfo_f.lub",
    "data/luafiles514/lua files/skillInfoz/skillinfo_f.lub",
    "data/luafiles514/lua files/newskillinfo/skillinfo_f.lub",
    "data/luafiles514/lua files/skillinfoz/JobInheritList.lub",
    "data/luafiles514/lua files/skillinfoz/jobinheritlist.lua",
    # 常用 data 表
    "data/msgstringtable.txt",
    "data/mapnametable.txt",
    "data/resnametable.txt",
    "data/mp3NameTable.txt",
]


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_version(path: Path) -> int:
    if not path.is_file():
        return 0
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except ValueError:
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="發布網頁說明／Lub 小補丁")
    parser.add_argument("--dry-run", action="store_true", help="只列出將同步的檔案")
    args = parser.parse_args()

    if not SRC.is_dir():
        print(f"找不到來源：{SRC}", file=sys.stderr)
        return 1

    DST.mkdir(parents=True, exist_ok=True)

    records: list[tuple[str, str, int]] = []
    copied = 0
    missing = 0

    for rel in MANIFEST:
        rel_norm = rel.replace("\\", "/")
        if Path(rel_norm).name.lower() in NEVER_PUBLISH_NAMES:
            print(f"  跳過（永不發布）：{rel_norm}")
            continue
        src_path = SRC / rel_norm
        # Windows 大小寫不敏感；若大小寫不同再試
        if not src_path.is_file():
            # 嘗試在同目錄不分大小寫找
            parent = SRC / Path(rel_norm).parent
            name = Path(rel_norm).name
            found = None
            if parent.is_dir():
                for child in parent.iterdir():
                    if child.is_file() and child.name.lower() == name.lower():
                        found = child
                        break
            if found is None:
                print(f"  跳過（無此檔）：{rel_norm}")
                missing += 1
                continue
            src_path = found
            # 清單仍用清單上的相對路徑（與 essential 一致）
        dst_path = DST / rel_norm
        if args.dry_run:
            print(f"  [dry] {rel_norm}")
            records.append((rel_norm, "dry", 0))
            continue

        dst_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_path, dst_path)
        digest = md5_file(dst_path)
        size = dst_path.stat().st_size
        records.append((rel_norm, digest, size))
        copied += 1
        print(f"  同步 {rel_norm} ({size} bytes)")

    if args.dry_run:
        print(f"dry-run 完成，清單 {len(MANIFEST)} 項")
        return 0

    # essential = 全部有同步到的檔
    essential_path = DST / "essential-files.txt"
    essential_path.write_text(
        "\n".join(r[0] for r in records) + ("\n" if records else ""),
        encoding="utf-8",
    )

    filelist_path = DST / "filelist.txt"
    with filelist_path.open("w", encoding="utf-8", newline="\n") as fh:
        fh.write("# 網頁說明／Lub 小補丁（非完整 client）\n")
        fh.write("# 格式: relative_path|md5|size\n")
        fh.write(f"# 檔案數量: {len(records)}\n\n")
        for rel, digest, size in sorted(records, key=lambda x: x[0].lower()):
            fh.write(f"{rel}|{digest}|{size}\n")

    version_path = DST / "version.txt"
    new_ver = read_version(version_path) + 1
    version_path.write_text(str(new_ver), encoding="utf-8")

    readme = DST / "README.txt"
    readme.write_text(
        "網頁客戶端「說明／Lua／Lub」小補丁目錄\n"
        "來源：桌面 自由仙境\n"
        "更新：python Pandas-1.2.4\\updater\\發布網頁說明補丁.py\n"
        "網址：http://127.0.0.1/webdata/ 或 http://freero.duckdns.org/webdata/\n"
        "地圖／精靈仍由 RemoteClient GRF 抽檔，不在此目錄。\n",
        encoding="utf-8",
    )

    print()
    print(f"已同步 {copied} 檔，缺檔跳過 {missing}")
    print(f"version.txt → {new_ver}")
    print(f"目錄：{DST}")
    print("玩家下次進網頁會依 MD5 重抓變更的 lub／說明。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
