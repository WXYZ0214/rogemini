---
trigger: always_on
description: 客戶端瘦身後的固定規則：本機保留網頁 Latin-1 精靈資料夾＋KEEP_WEB_SPRITES.flag，玩家端（patch／filelist／rogrf／安裝包）一律不得出現
source: .cursor/rules/client-slim-web-sprites.mdc
---

# 客戶端瘦身／網頁精靈資料夾（2026-10-11 主人定案）

一句話：**flag 與兩個 Latin-1 資料夾「本機要有、玩家不要有」。**

| 位置 | `data\sprite\·Îºê`、`data\sprite\¾Ç¼¼»ç¸®` | `KEEP_WEB_SPRITES.flag` |
|---|---|---|
| 本機 `C:\Users\adi\Desktop\自由仙境` | **必須保留**（ROWEB RemoteClient 經 `DATA_OVERRIDE` 讀） | **必須保留**（根目錄空檔；`CleanWebSprites.bat` 見到就拒刪） |
| 桌面 `filelist.txt`（patch／rogrf） | 不列入（`發布客戶端更新.py` 的 `WEB_ONLY_SPRITE_DIRS`） | 不列入（`EXCLUDED_NAMES`＋明確檢查，混入即中止發布） |
| `htdocs\patch`、`D:\rogrf` 實體檔 | 照留（只是不列清單），**不要刪** | **不可出現**（發布腳本見到會印警告） |
| 新玩家安裝包 ZIP | 整個不放 | **不可放** |

## 本機禁止

- 禁止在本機 `自由仙境` 執行 `CleanWebSprites.bat`
- 禁止刪除上面兩個資料夾或 `KEEP_WEB_SPRITES.flag`
- 例外：主人日後決定 ROWEB 改為只讀 `D:\web_grf_out`，**並明確下令**，才可移除

## 玩家端

- 兩資料夾內容由 `freero_ext.grf`（`DATA.INI` 第 6 格）提供；`DATA.INI` 固定排 filelist **最後一行**
- `CleanWebSprites.bat`：**純 ASCII、無 BOM、CRLF**（所有 `.bat` 一律 ASCII）；`DeleteList.txt`：**UTF-8**（無 BOM）
- 以後要讓玩家刪檔：**只改 `DeleteList.txt`** → 放進 `htdocs\patch` → 依主人命令發布；**BAT 不動**
- dgVoodoo 三檔（`DDraw.dll`、`D3DImm.dll`、`dgVoodoo.conf`）同樣不進 filelist（既有規則）

## 打包新玩家 ZIP

- 排除：`KEEP_WEB_SPRITES.flag`、兩個 Latin-1 資料夾、`.cursor`、`.devin`、測試殘檔（如 `tools_cleanup_test_list.txt`、`啟動_徽章測試.bat`）、`.bak*`／`.backup_*`／`.disk_bak`
- 包內 `local_version.txt` 只有在「＝伺服器 `version.txt`」且「包內檔案與當版 filelist **逐項 MD5 全部一致**」時才可寫最新版號
- 打完用 `zipfile` 唯讀目錄確認：無 flag、無兩資料夾

## ROWEB 資源來源

- 網頁資源＝`D:\web_grf_out`（GRF）＋本機 `自由仙境` 散檔（`DATA_OVERRIDE`）
- `D:\rogrf` **不是**網頁主來源；發布腳本對它只複製、不刪

細節：`客戶端更新.md` §四、`更新教學.md` 教學 D／E、`record.md` 2026-10-11。
