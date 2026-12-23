---
trigger: glob
glob: npc/**/*.txt,npc/**/*.conf
description: NPC 腳本繁體化與修改規範（只翻對話）
source: .cursor/rules/npc-scripts.mdc
---

# NPC 腳本規則

## 檔名命名（重要）

- **新增的自製 NPC 檔案一律用繁體中文命名**（如 `裂界紀元_第1章.txt`、`骰子.txt`），方便主人尋找
- 官方既有英文檔（如 `warper.txt`）維持原名，不強制改
- 中文檔名同樣要在 `npc/scripts_custom.conf` 註冊

## 只翻譯這些

- `mes "..."`、`select("...")`、`dispbottom "..."`、`waitingroom "..."`
- NPC 顯示名稱（`script` 後名稱）可翻

## 禁止翻譯

函數名、變數、腳本指令、陣列名、標籤名（如 `OnInit:`、`Mission_Status:`）

## 保留

顏色碼 `^1A66FF` 等；註解可選翻

## 流程

1. 小段修改；註冊新腳本到 `npc/scripts_custom.conf`
2. 測服改完用 `@reloadnpcfile <檔>`（或 `@reloadscript`），勿為純腳本改動重啟 map-server；正式服只能逐檔重載（見 `prod-hot-reload.mdc`）
3. 危險自製 NPC（銀行/暗殺者等）已停用者，啟用前須先修漏洞（見 `規則.md`）

## 相關規則（勿重複整份）

- **語法百科必讀** → 根目錄 `NPC語法.md`（rule `npc-script.mdc`）
- 編碼 Big5／禁 UTF-8 整檔覆寫 → `npc-script-encoding.mdc`
- 單行 `query_sql`、`close2`、parse 排查 → `npc-script-syntax.mdc`
- 實作步驟 → skill `npc-script-edit`
