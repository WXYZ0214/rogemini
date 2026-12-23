---
description: 自由仙境三專案路徑、角色與必讀文件索引
alwaysApply: true
---

# 工作區總覽

| 角色 | 路徑 |
|------|------|
| 服務端（開發／編譯／本機測試） | `C:\Users\adi\Desktop\Pandas-1.2.4` |
| 服務端（**正式運行**） | `C:\Users\adi\Desktop\開服` |
| 正式客戶端 | `C:\Users\adi\Desktop\自由仙境`（freero.exe, 2025-07-16 kRO） |
| WEB 客戶端 | `C:\Users\adi\Desktop\ROWEB` |

> **開發在 Pandas、正式在開服。** 部署與啟動皆須主人明確下令；詳見 `prod-dev-environments.mdc`、`compile-deploy.mdc`。

## 必讀文件（改功能前）

- `AGENTS.md` — 總規則、稱號、簽到
- `規則.md` — 修改規範、Win32 編譯、安全設定
- `專案導覽.md` — 目錄結構、autofarm
- `record.md` — 所有動作記錄（改完必寫）
- **`客戶端更新.md`** — 增量發布／禁止整包重灌 patch（必守）
- **`更新教學.md`** — 桌面 patch／網頁 webdata 一步步怎麼發更新（教學 F＝公開站重打 Online.js）
- **`開服與客戶端更新.md`** — 服務端／ROWEB 怎麼開、更新檔放哪、跑哪個 bat（總覽）
- **`ROWEB/公開站單檔與更新.md`** — 公開站跟原本差在哪、玩家網址、三條更新路
- 相關功能文件：`VIP系統.md`、`新增道具.md`、`自動練功系統.md`、`GM指令清單.md`、`服飾系統.md`／`服飾.md`

## 核心約束

- 不確定需求先問主人（adi），不猜測意圖
- **不確定施作應在測試服（Pandas）還是正式服（開服）時，必須先問主人，不可自行揣測**（詳見 `prod-dev-environments.mdc`）
- 源碼與編譯在 **Pandas-1.2.4**；**正式開服**在 `C:\Users\adi\Desktop\開服`（部署後用該目錄控制器／`runserver.bat`）
- 伺服器 PACKETVER = `20250716`；資料庫查詢預設 Pre-Re（地圖除外可用 R）
- 回覆使用繁體中文
- **問主人時用一般文字列出問題**（主人偏好純文字，不要用 AskQuestion 選單表單）

## 專題規則索引（動手前對照）

| 情境 | 規則 |
|---|---|
| 正式服不關服套用（reloadnpcfile、db reload、主控台） | `prod-hot-reload.mdc` |
| 測服→正式服同步幾個檔、換 exe | `prod-partial-sync.mdc` |
| 編譯後寫 record「待上線」＋MD5（沒寫則 18:00 不自動換正式 exe） | `prod-exe-pending.mdc` |
| 檔案編碼（Big5 NPC、ASCII bat、BOM ps1）與存檔驗證 | `encoding-and-file-ops.mdc` |
| 資料庫查詢／寫入、帳密 | `database-safety.mdc` |
| 會給 P點的道具／GM 指令 | `gm-no-cash.mdc` |
| BOSS／MVP 血量 | `boss-mvp-hp.mdc` |
| 客戶端瘦身、安裝包 ZIP | `client-slim-web-sprites.mdc`、`客戶端更新.md` §四、`更新教學.md` 教學 E |
| 公開站網頁程式（`ROWEB/src`） | `ROWEB/公開站單檔與更新.md`、`更新教學.md` 教學 F（**不是** patch／webdata） |

## 控制器與「Web」

- 控制器「一鍵啟動」含 **login／char／map／web-server.exe**（rAthena 的 web API）
- **ROWEB**（瀏覽器客戶端 + RemoteClient `:3338`）另用 `ROWEB\啟動.bat`，不在控制器內
