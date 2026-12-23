---
name: compile-and-deploy
description: >-
  Pandas 服務端 Win32 安全編譯（測服）；正式服換 exe 須主人下令。Use when compiling, MSBuild,
  runserver, 0xc000007b, map-server rebuild, 安全編譯, swapping exe to 開服, or restarting after C++ changes.
---

# 編譯與開服（Pandas-1.2.4）

> 環境：`Pandas-1.2.4`＝測服（開發／編譯）；`C:\Users\adi\Desktop\開服`＝**正式服（對外運行中）**。規則見 `.cursor/rules/compile-deploy.mdc`、`prod-partial-sync.mdc`。

## 關服／編譯前（必做，主人明確說「編譯」才可執行）

1. 修改完代碼／專案後，**先向主人回報改了什麼**。
2. **只有主人明確說「編譯」時才可執行編譯**！未獲得明確指令前，**嚴禁自行執行任何編譯動作**。
3. 若需關閉伺服器亦須取得明確同意；**編完不要自動開服**，提醒主人自己啟動。
4. `部署到開服資料夾.ps1` 會整包覆寫正式服，**只有主人明確下令「部署」才可跑**；只換 exe／幾個檔 → 走下方「換正式 exe」。

## 何時需要

- 改了 `src/` →（經同意）編譯 → 提醒主人重開測服 map 測試  
- 只改 `npc/` → 測服 `@reloadnpcfile <檔>`（或 `@reloadscript`）；正式服見 `prod-hot-reload.mdc`（禁止全域 `@reloadscript`）  
- 只改部分 `db/import` → reload 或經同意重啟 map
- **只改客戶端**（iteminfo、spriterobe*、transparentItem、精靈、`data\` 散裝）→ **不必編譯、不必關服**；玩家重開客戶端即可

## 客戶端／服飾更新（不需編譯）

| 改動 | 動作 |
|------|------|
| 一般道具 iteminfo | 同步 patch／webdata；`@reloaditemdb`；玩家重開客戶端 |
| **時裝外套 Costume_Garment** | 見 **`自創.md` §八**、skill **`costume-items`**：View、ClassNum、spriterobe*、**transparentItem**、로브 精靈、ACP 煎粽 |
| 頭飾 Costume | 見 **`costume-items`**、**`服飾系統.md`**：AccName／精靈 |

`DATA.INI` 第 2 項為 `data` 時，lub／精靈可**散裝**在 `自由仙境\data\`，無須打 GRF。

## 編譯（固定 Win32）

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\安全編譯.ps1
```

（腳本＝`rAthena.sln /p:Configuration=Release /p:Platform=Win32 /m:2 /p:CL_MPCount=1 /nodeReuse:false`＋`start /belownormal` 低優先權）

### 編譯不可吃滿 CPU（必守）

- **禁止**直接呼叫 MSBuild.exe；一律 `安全編譯.ps1`
- `/m:2` 只限專案數；vcxproj 開 `/MP`，每專案仍吃滿核心 → **必須** `/p:CL_MPCount=1`（腳本已含）
- 預設約 2 個編譯器＋低優先權；主人同意才可調 `-Projects`（≤4）／`-CompilersPerProject`（≤2），禁止全核心
- **原因**：編測服時玩家／本機可能正在玩，限核是為避免遊戲 LAG

禁止：x64、單一 vcxproj、`/t:map-server`

### 編譯腳本本身

- `安全編譯.ps1` 必須是 **UTF-8 with BOM**（開頭 `EF BB BF`）。2026-10-10 被存成無 BOM＋LF → PowerShell 5.1 以 Big5 讀中文註解 → 0.4 秒就解析失敗、根本沒編。
- 跑完看 `EXIT=0`、0 錯誤；用 MD5 確認哪些 exe 真的有變（增量編譯常常只重連結 `map-server.exe`）。

## 換正式 exe（主人同意編譯＋下令同步正式後）

1. 確認正式對應進程已停止（Windows 執行中的 exe 無法覆蓋；停服也須主人下令、先公告）
2. 只換 MD5 有變的 exe；先備份原檔到 `開服\backup\<名稱>_<時間>\`
3. `[IO.File]::ReadAllBytes`／`WriteAllBytes` 覆蓋（或先寫 `.new` 驗證再改名），覆蓋後 MD5＝測服
4. 不碰 `開服\conf\import\*`；**不要幫主人開服**；寫 `record.md`（新舊 MD5、備份位置）

細節見 `.cursor/rules/prod-partial-sync.mdc`。

## 開服（須主人明確下令才幫忙啟動）

- 測服：本目錄 **自由仙境控制器**（一鍵含 login／char／map／**web-server**）或 `runserver.bat`  
- 正式：`C:\Users\adi\Desktop\開服\自由仙境控制器.exe` 或該目錄 `runserver.bat`  
- ROWEB 另開 `ROWEB\啟動.bat`（重啟規則見 ROWEB `roweb-restart.mdc`）  
- 預設由主人自己開；AI 只說明怎麼開。

## 收尾

更新 `record.md`：**改了什麼、新 exe MD5、測好沒有、標待上線**。沒這行則 18:00 不自動換正式 exe（`.cursor/rules/prod-exe-pending.mdc`）。
