---
name: freero-ui
description: >-
  FreeRO_UI 懸浮窗（DLL、@autofarm ui、狀態檔 HTTP、gone/seen 連線偵測）。Use when FreeRO_UI、
  懸浮窗、@autofarm ui、afui、FreeRO_UI.dll、掛機 UI、tools/FreeRO_UI, or compiling FreeRO_UI.
---

# FreeRO_UI

## 權威

先讀 [`tools/FreeRO_UI/README.md`](../../../tools/FreeRO_UI/README.md)。協定細節以 README 為準。

## 定位

- 客戶端 `FreeRO_UI.dll`：掛機懸浮窗（**無** API Hook／不竄改 D3D）
- 送指令：模擬聊天打 `@autofarm ...`
- 讀狀態：WinHTTP GET → PHP 讀 map 寫的狀態檔（非 `#AFUI` 聊天）

## 關鍵指令／路徑

| 項目 | 說明 |
|------|------|
| `@autofarm ui <token>`／`ui off` | 開／關本玩家狀態檔 |
| `@autofarm scan`／`set`／`mset`／`start`／`stop` | 掃描補品、設定、開關掛機 |
| `afui_data_dir:` | `conf/import/map_conf.txt`；未設＝UI 功能關 |
| 狀態檔 | `<afui_data_dir>/<md5(token)>.txt`（勿放 htdocs 可直連路徑） |
| HTTP | 例 `http://…/api/afui_test/s.php?t=<token>`（`FreeRO_UI.ini` 的 `http_base`） |

日誌常見 **`map connection seen`／`gone`**：DLL 以 TCP 表偵測是否連上 map 埠（`map_ports`）；換圖／斷線會重同步 `@autofarm ui`。

## 修法選項／編譯界線

| 改動 | 要編譯什麼 | 誰下令 |
|------|------------|--------|
| DLL／`main.cpp`／ini 預設 | `tools/FreeRO_UI/build.bat` → `FreeRO_UI.dll` | 主人說「編譯」才編 DLL |
| 服務端 afui 寫檔／`@autofarm ui` | `map-server`（`安全編譯.ps1`） | 主人說「編譯」 |
| 僅管家腳本白名單（如無限水） | NPC `@reloadnpcfile` | 可不編譯 map／DLL |
| 給玩家 | 本機 DLL → 主人下令再進 patch／升 version | 見 `client-patch-update` |

執行中的 `freero.exe` 會鎖 DLL：可先寫 `FreeRO_UI.dll.new`，關客戶端後改名。

## 安全

- token 勿寫進 log／record／對話
- 正式 `http_base`／`afui_data_dir` 與測服不同；勿整檔蓋 `開服\conf\import\*`
