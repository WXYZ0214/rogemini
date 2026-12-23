---
trigger: always_on
description: 正式服（開服）不關服熱重載：console_reload.py 送主控台、逐檔 reloadnpcfile、禁止全域 @reloadscript、db reload 用法
source: .cursor/rules/prod-hot-reload.mdc
---

# 正式服熱重載（須主人下令才做）

前提：主人已明確下令「同步／套用到正式服」。測服可用 GM 帳號在遊戲內打指令；**正式服一律走主控台**。

## 送指令的方法

- 工具：`tools\console_reload.py`（附加到 map-server 主控台輸入）。**複製到 `%TEMP%` 執行，用完刪除**。
- 找 PID：只認路徑在 `C:\Users\adi\Desktop\開服\` 的 `map-server.exe`（測服同名進程不要送錯）。
- 用法：`python %TEMP%\console_reload.py <PID> "<指令>" %TEMP%\out.txt [等待秒數]` → 讀 out.txt 的 AFTER 段確認結果與錯誤。
- 指令格式：`admin:@reloadnpcfile npc/custom/某檔.txt`；db 重載如 `reloadmobdb`、`reloaditemdb`、`reloadskilldb`、`admin:@reloadinstancedb`（record 皆有成功紀錄）。
- 腳本若回報 `ABORT: console input buffer not empty`（exit 4）＝主控台有人在打字／別的工作者在送 → **等一下再試，不要並行硬送**；一次只送一個指令，看完結果再送下一個。

## NPC 腳本

- **禁止全域 `@reloadscript`**：會重置綿綿島肉鴿、所有副本、道館、攻城／活動計時器與玩家 `addtimer`，曾導致 map 崩潰。
- 已載入的檔：`@reloadnpcfile <路徑>`；或 `@unloadnpcfile <路徑>` → `@loadnpc <路徑>`。新檔：先在 `開服\npc\scripts_custom.conf` 加行（見 `prod-partial-sync.mdc`）再 `@loadnpc`。
- 重載前評估：檔內有副本（`instance_*`）、玩家個人 `addtimer`（例：`線上積分.txt` 會中斷線上玩家計時）、活動進行中（例：攻城掠地 22:00～22:15）→ 避開活動時段、確認無進行中副本，或先跟主人說影響。
- 看結果：OnInit 數量、無 `parse`／`Unexpected`／`Function not found`／`infinity loop` 錯誤。

## 資料庫 yml

| 改了 | 指令 | 注意 |
|---|---|---|
| `mob_db*.yml`／`mob_avail.yml` | `reloadmobdb` | 場上已存在的怪保持舊值，重生後才套新值 |
| `item_db.yml`／`item_cash.yml` | `reloaditemdb` | |
| `skill_db.yml`／`skill_damage_db.txt` | `reloadskilldb` | |
| `instance_db.yml` | `@reloadinstancedb` | 再逐檔重載副本 NPC |
| `attendance.yml` | `reloadattendancedb` | |
| `conf/battle/*` | `@reloadbattleconf` | 部分設定（如怪物 HP 倍率）不會重算現有怪 |

改 `src/` 不能熱重載：須主人同意編譯並換 exe（見 `prod-partial-sync.mdc`、`compile-deploy.mdc`）。每次熱重載都寫 `record.md`（PID、指令、時間、結果）。
