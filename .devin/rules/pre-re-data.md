---
trigger: always_on
description: Pre-Renewal 數據優先；查技能/道具/怪物/掉落時強制走 pre-re
source: .cursor/rules/pre-re-data.mdc
---

# Pre-Re 數據規則

伺服器為 **進階二轉 Pre-Renewal（R 前）**。

| 類型 | 查詢位置 |
|------|----------|
| 道具 / 怪物 / 技能 / 掉落 / 公式 | `db/pre-re/` |
| 怪物生成 | `npc/pre-re/mobs/` |
| 地圖 | 可用 R 版地圖相關資料 |

禁止用 Renewal（`db/re/`）數據回答遊戲數值問題，除非使用者明確要求 R 版。
