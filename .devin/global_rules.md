# Pandas-1.2.4 Devin 設定索引（鏡像）

> **2026-11-07 定案**：**權威在 repo 根目錄 MD + `.cursor/`**；`.devin/` 只是從 Cursor 轉製的**鏡像**，供 Devin CLI 讀取。**與 `AGENT_RULES.md`、`AGENTS.md`、`.cursor/rules/*.mdc` 衝突時一律以後者為準。** 舊版「Devin 優先讀 `.devin`」已作廢。
>
> 同步方式：以 `.cursor/rules/*.mdc`、`.cursor/skills/*/SKILL.md` 為源，輸出到 `.devin/rules/*.md`、`.devin/skills/*/SKILL.md`（維護時兩邊內容應等價）。

> ⛔ **`npc/**/*.txt` 是 Big5／CP950＋CRLF**：禁止 UTF-8 讀寫工具寫入。詳見 `AGENTS.md`、`.cursor/rules/encoding-and-file-ops.mdc`、`npc-script-encoding.mdc`。

本檔為 Devin 在本專案的索引；always-on 細節在 `.devin/rules/`，skill 在 `.devin/skills/`。

## 所有 AI 先讀什麼

1. **Repo 根目錄** `AGENT_RULES.md` — 簡明、路徑、老闆必守、多 AI 索引（**不在 `.devin/` 裡**）
2. **Repo 根目錄** `AGENTS.md` — 完整總規則（**唯一一份**；`.devin/` 不重複放 AGENTS.md）
3. 本目錄 `rules/`、`skills/` — 僅專題規則／skill **鏡像**

## Rules（`.devin/rules/`，共 28 檔 ← `.cursor/rules/*.mdc`）

| 檔案 | trigger | 用途摘要 |
|------|---------|----------|
| `workspace-overview.md` | always_on | 工作區角色、必讀文件、核心約束 |
| `coding-standards.md` | always_on | 打補釘、禁刪、record、效能 |
| `compile-deploy.md` | always_on | 編譯須主人下令、安全編譯.ps1 |
| `client-patch-update.md` | always_on | 增量發布、patch + webdata |
| `publish-only-on-request.md` | always_on | 預設不發布客戶端 |
| `pre-re-data.md` | always_on | Pre-Re 數據查詢位置 |
| `custom-catalog.md` | always_on | 自創必寫 `自創.md` |
| `prod-dev-environments.md` | always_on | 測服／正式路徑與埠 |
| `prod-hot-reload.md` | always_on | 正式熱重載、禁 @reloadscript |
| `prod-partial-sync.md` | always_on | 局部同步開服、scripts_custom.conf |
| `prod-exe-pending.md` | always_on | 待上線、18:00、MD5 |
| `encoding-and-file-ops.md` | always_on | 編碼、NPC 位元組編輯 |
| `database-safety.md` | always_on | DB 3308/3306、SELECT 預設 |
| `vip-rules.md` | always_on | VIP 新制（老闆 2026-10-24） |
| `discord-chat-policy.md` | always_on | Discord 頻道用途 |
| `gm-staff-trade-watch.md` | always_on | GM 員工帳外流監控 |
| `gm-no-cash.md` | always_on | 禁間接 P 點道具 |
| `boss-mvp-hp.md` | always_on | BOSS/MVP 血量 yml |
| `client-slim-web-sprites.md` | always_on | 網頁精靈資料夾、KEEP_WEB_SPRITES |
| `client-encoding.md` | glob | iteminfo 等 Latin1 編輯 |
| `item-db.md` | glob | item_db.yml BOM／雙寫 |
| `npc-scripts.md` | glob | NPC 繁體化邊界 |
| `npc-script.md` | glob | NPC 編輯總覽 |
| `npc-script-encoding.md` | glob | NPC Big5 位元組 |
| `npc-script-syntax.md` | glob | mes/select/close2 語法 |
| `custom-skill.md` | glob | 自創技能 FR_* |
| `custom-skill-status-icon.md` | glob | 狀態列圖示 |
| `debug-packet-console.md` | glob | 封包除錯 |

## Skills（`.devin/skills/`，共 6 個 ← `.cursor/skills/`）

| Skill | 觸發情境 |
|-------|---------|
| `add-custom-item` | 道具、item_db、iteminfo |
| `client-encoding` | Big5/EUC-KR lub 安全編輯 |
| `compile-and-deploy` | 編譯、重啟（須主人下令） |
| `costume-items` | 服飾、Costume、AccName |
| `npc-script-edit` | npc/*.txt、Big5、reload |
| `custom-skill` | 自創技能服務端＋客戶端 |

可用 `/skill-name` 呼叫，或讓 Devin 自動觸發。

## 其他工作區

| 工作區 | 規則權威（不在本 git） |
|--------|------------------------|
| ROWEB | `C:\Users\adi\Desktop\ROWEB\.cursor\rules\`（`roweb-overview`、`roweb-restart`、`robrowser-conventions`） |
| 自由仙境 | 客戶端本機；發布規則見 Pandas `客戶端更新.md` |

## 與 Cursor 的關係

| 項目 | 說明 |
|------|------|
| `AGENTS.md` | Cursor／Devin／Arena 共用 always-on 總規則 |
| `.cursor/rules/*.mdc` | **權威**；Cursor 直接讀 |
| `.cursor/skills/*/SKILL.md` | **權威**；Cursor Agent 讀 |
| `.devin/rules/*.md` | **鏡像**；改規則時先改 `.cursor` 再同步 `.devin` |
| `.devin/config.local.json` | 本機權限白名單 |
| `.devin/workflows/review.md` | code review workflow |

## 維護原則

- **禁止**在 `.devin/` 單獨長期維護與 `.cursor` 不同的規則
- 新增 rule：先 `.cursor/rules/<name>.mdc`，再同步 `.devin/rules/<name>.md`
- 新增 skill：先 `.cursor/skills/<name>/SKILL.md`，再複製到 `.devin/skills/`
