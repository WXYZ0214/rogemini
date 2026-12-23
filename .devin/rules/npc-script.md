---
trigger: glob
glob: npc/**/*.txt,npc/**/*.conf
description: 寫／改 NPC 腳本前必讀 NPC語法.md；遵守 Big5、單行 SQL、close2、測服慣例
source: .cursor/rules/npc-script.mdc
---

# NPC 腳本（必讀 NPC語法.md）

## 開始前（強制）

1. **先 Read** 專案根目錄 `NPC語法.md`（變數、流程、常用指令參數、Pandas 專用、常見坑）。
2. 參數不確定再查 `doc/script_commands.txt`（搜 `*指令名`）或 `doc/pandas_script_commands.txt`。
3. 實作步驟跟 skill `npc-script-edit`。

## 本服慣例（摘要）

- **Big5** 編碼；勿 UTF-8 整檔覆寫中文（詳 `npc-script-encoding.mdc`）
- **只翻** `mes`／`select`／`dispbottom`／`waitingroom` 文字；不翻函數／變數／標籤（詳 `npc-scripts.mdc`）
- **`query_sql` 單行**；`mes` 後要有 `next`／`close`／`close2`／`select`／`end`（詳 `npc-script-syntax.mdc`）
- **`input` 前禁止 `close2`（硬規則）**：只能 `mes` → `next` → `input` → `close2`。寫成 `next; close2; input;` 會讓輸入完的對話框**沒有 Next／沒有關閉鈕／選單送不出**，且伺服器不報錯（詳 `npc-script-syntax.mdc`、`NPC語法.md` §5）
- 長運算：`close2` → 再算 → `dispbottom`（勿再 `close`）；大量迴圈用 `freeloop(1)` 並在離開時還原，避免超過 `check_gotocount` 2048 被 `infinity loop !` 中止（攻城掠地、天賦都踩過）
- 測服 Pandas 改完 `@reloadnpcfile <檔>`（或 `@reloadscript`）；正式開服須主人下令，且**只能逐檔重載、禁止全域 `@reloadscript`**（`prod-hot-reload.mdc`）；高頻少 SQL
- **AI 編輯工具會把 Big5 檔存成 UTF-8**：改中文 NPC 用 bytes 方式，存檔後必驗（`encoding-and-file-ops.mdc`）

## 禁止

- **在 `input` 之前放 `close2`**（對話會卡死無按鈕）
- 自創非官方／非 Pandas 語法
- 未讀 `NPC語法.md` 就大段新寫腳本
- 純腳本卻關服編譯或擅自部署開服
