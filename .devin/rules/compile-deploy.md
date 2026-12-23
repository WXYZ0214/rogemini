---
trigger: always_on
description: 改源碼需編譯時關服／編譯須先經主人同意；Win32 編譯後部署至開服正式環境
source: .cursor/rules/compile-deploy.mdc
---

# 編譯與開服（Pandas-1.2.4）

## 環境分工

| 目錄 | 用途 |
|------|------|
| `Pandas-1.2.4` | 開發、編譯、**本機測試**（`127.0.0.1`） |
| `開服` | **正式對外**（`freero.duckdns.org`）；部署後從此啟動 |

## 關服／編譯須主人明確說「編譯」才可執行（最高優先）

凡修改 `src/`（或任何需要重新編譯才能生效的改動、專案、DLL），在修改完成後：
1. **先向主人回報修改內容與影響**。
2. **只有主人明確說「編譯」時才可執行編譯**！未獲得主人明確下令「編譯」前，**嚴禁自行執行任何編譯動作**（包含 `安全編譯.ps1`、`MSBuild`、`build.bat` 或任何 Visual Studio 編譯命令）。
3. 關閉／停止 login、char、map、web-server 亦須主人同意。

流程：修改代碼 → **向主人回報改動** → **等主人明確說「編譯」** →（若需關服先獲同意）關服 → 安全編譯 → **提醒主人自行啟動**測試。

## 啟動伺服器（須主人明確下令）

**預設不要幫主人開服。** 編譯或改檔完成後，僅說明如何手動啟動，**不要**執行：

- `runserver.bat start`／`stop`
- `自由仙境控制器.exe`
- `部署到開服資料夾.ps1`（亦須主人另下部署命令）
- `ROWEB\啟動.bat`／`停止.bat`

僅當主人**明確說**「幫我啟動伺服器／開服／重啟四端／啟動 ROWEB」時，才可執行啟動。

禁止：改完自動關服、編譯、部署、啟動一條龍。

僅改 `npc/`、可用 `@reload*` → 不關服、不編譯、不啟動。

## 編譯（必須 Win32）

在 `C:\Users\adi\Desktop\Pandas-1.2.4`，**一律用安全編譯腳本**：

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\安全編譯.ps1
```

腳本內容固定為：`rAthena.sln /p:Configuration=Release /p:Platform=Win32 /m:2 /p:CL_MPCount=1 /nodeReuse:false`，並以 **`start /belownormal`（低優先權）** 啟動。

### 編譯不可吃滿 CPU（必守）

- **禁止**直接呼叫 MSBuild.exe 編譯；必須透過 `安全編譯.ps1`（腳本已寫死所有限制）
- **只有 `/m:2` 不夠**：`/m` 只限制「同時幾個專案」；vcxproj 開了 `MultiProcessorCompilation`（`/MP`），每個專案仍會開滿全部核心（本機 24 執行緒）→ **必須同時加 `/p:CL_MPCount=1`** 限制每專案編譯器數（2026-10-05 實際吃滿 CPU 的原因）
- 預設總共約 **2 個編譯器**（2 專案 × 1）＋低優先權；主人同意才可調高 `-Projects`（上限 4）／`-CompilersPerProject`（上限 2），**禁止**全核心
- **禁止**裸 `/m`／裸 `/maxcpucount`、拿掉 `CL_MPCount`、用一般優先權執行
- **原因**：編測服時玩家／本機可能正在玩；限核＋低優先權是為避免遊戲 LAG、本機卡死

- **禁止 x64**
- **必須編譯整個 `rAthena.sln`**
- **`安全編譯.ps1` 必須保持 UTF-8 with BOM**：存成無 BOM 時 PowerShell 5.1 以 Big5 讀中文註解 → 解析失敗、根本沒編（2026-10-10）。改這支腳本後先確認開頭是 `EF BB BF`。
- 主人同意「快速編譯」時上限是 `.\安全編譯.ps1 -Projects 4 -CompilersPerProject 2`（腳本參數已限制，不可再高）

編譯產出直接落在本目錄（login/char/map/web-server.exe）。**編完立刻寫 `record.md`**：改了什麼、新 exe MD5、測好沒有、標 **待上線**；沒寫則 18:00 維護**不自動換**正式程式（見 `prod-exe-pending.mdc`）。**主人下令部署**後才執行 `.\部署到開服資料夾.ps1`（整包覆寫）；只換幾個 exe／檔時改走 `prod-partial-sync.mdc`（先停正式進程、備份、只換 MD5 有變的 exe）。**主人自行**在對應目錄啟動服務。

## 重啟範圍（須主人下令才執行停／開）

| 改動 | 動作 |
|------|------|
| 僅 `npc/` | 測服 `@reloadnpcfile`（或 `@reloadscript`）；**正式服禁止全域 `@reloadscript`**，見 `prod-hot-reload.mdc` |
| `src/map/` 等 | 經同意編譯後，**提醒主人手動**重啟 map 或四端 |
| `src/char/` / `src/login/` | 經同意編譯後，**提醒主人手動**重啟對應端 |

## 客戶端檔同步

改 `enumvar.lub` 等後：先只改本機 `自由仙境`；主人下令發布時才複製到 `C:\xampp\htdocs\patch\` 並跑 `發布客戶端更新.bat`＋網頁 `發布網頁說明補丁.bat`（見 `client-patch-update.mdc`；單跑 `make_filelist.py` 是舊流程，不會升 webdata）。改 `ROWEB/src` 不是編譯 exe，走 `更新教學.md` 教學 F。
