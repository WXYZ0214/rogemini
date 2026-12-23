---
trigger: always_on
description: 客戶端增量更新規範——禁止整包重灌／強制全量下載
source: .cursor/rules/client-patch-update.mdc
---

# 客戶端更新（增量 only）

目標：**玩家只下載有變更的檔**，禁止搞成「再下一整包客戶端」。

## 正確流程（日常）

1. 改檔先寫入 **`自由仙境`**（本機正式客戶端）
2. **只複製本次有改的檔**到 `C:\xampp\htdocs\patch\`（保持相對路徑）
3. 跑 **`C:\xampp\htdocs\發布客戶端更新.bat`**（或 `updater/發布客戶端更新.py`）
   - 依 MD5 **增量**同步到 `D:\rogrf`
   - 重建兩邊 `filelist.txt`、統一升 `version.txt`
   - 同時自動把本機 `自由仙境\local_version.txt` 寫成同一版（安裝包來源；打包前確認本地版本＝伺服器版本；此檔不進 filelist）
4. **網頁端必做（不可漏）**：同一批變更（尤其 `iteminfo_sak.lub`／說明／lub）複製到 `C:\xampp\htdocs\webdata\` → 跑 **`發布網頁說明補丁`**（升 webdata version／MD5）
5. 寫 `record.md`（桌面 version ＋ **webdata version**）

> **血淚教訓**：只發桌面 patch、沒更 webdata → 網頁仍顯示舊說明（例如防禦還是 80）。主人說「發布」＝**桌面＋webdata 都要**。

僅改說明／lub、網頁要小清單時：用 **`發布網頁說明補丁`** → `C:\xampp\htdocs\webdata\`（**不要**跟桌面 14 萬 filelist 混成一次全量）。  
**改完 webdata 磁碟後一定要跑腳本升 version／MD5**，否則網頁 IndexedDB 會一直吃舊檔。

細節見根目錄 **`客戶端更新.md`**、操作步驟 **`更新教學.md`**。

## 嚴禁（會逼玩家狂下）

- 把整個 `自由仙境`／整包 GRF **清空重灌**進 `patch`
- 刪掉或重寫整份 `filelist` 後用「全新清單」逼對齊
- 無變更還手動狂升 `version`、或對無關大檔整批重算 MD5
- 用 `Copy-Item`／解包腳本把數十萬散檔一次蓋進 patch
- 換檔後不跑發布／`make_filelist`（MD5 對不上 → 玩家反覆失敗重抓）
- **只更新 patch／rogrf、忘記 webdata**（網頁玩家永遠舊檔）

## 觀念

| 誤解 | 事實 |
|------|------|
| filelist 有 ~15 萬行＝每次下 15 萬檔 | **已改精簡清單**（約兩千檔）；更新器只下 **缺少／MD5 不同** 的檔 |
| 自創 robe 一定要整包 | 單件 robe 可上千小檔；日後優先打 **`custom.grf`** 再只更新 1 檔 |
| 桌面發過網頁就會新 | **錯**。網頁走 `webdata`＋IndexedDB，必須另發網頁補丁 |

`iteminfo_sak.lub`（約 16MB）一改會整檔重下——正常；**桌面 patch 與 webdata 都要換**；勿順便連帶改到其他無關大資源。

## 公開站前端（2026-10-21）

玩家網址不變。改說明／lub／圖 **不必**重打 `Online.js`。只有改 `ROWEB/roBrowserLegacy/src` 才要 `npm run build -- -O -T -m` 並改 `ro-web.html` 的 `?v=`（見 `更新教學.md` 教學 F、`ROWEB/公開站單檔與更新.md`）。
