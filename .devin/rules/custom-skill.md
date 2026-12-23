---
trigger: glob
glob: - src/map/skill.*
description: 碰到新增／自創技能（FR_*）時必讀 custom-skill skill 與 自創技能.md
source: .cursor/rules/custom-skill.mdc
---

# 自創技能（必讀 skill）

凡任務涉及 **新增技能／自創技能／`FR_*`／SkillInfoList／skillicon／EFST_FR_／學習書永久學會**，開工前**必須**依序讀：

1. `.cursor/skills/custom-skill/SKILL.md`（檢查清單；文首「其他」分頁慣例）
2. 根目錄 `自創技能.md`（完整流程＋§3.0 其他分頁＋ID 占用＋範例）

有時效或 SC → 另遵守 `.cursor/rules/custom-skill-status-icon.mdc`（獨立 EFST＋stateicon＋倒數＋**獨立狀態圖**）。

## 技能／狀態圖必須獨立繪製（主人定案・必守）

- **以後自創技能都要繪製圖片**；需要上狀態的也要有**狀態圖片**。
- **禁止沿用同一張圖一直用**——每一招要有**自己的設計風格**（技能圖＋狀態圖皆然）。
- 交付：三套 UI `item\FR_*.bmp`（＋建議 skillicon）；有 SC → `effect\FR_*.tga`＋stateicon；風格可辨識、**不與其他 `FR_*` 共用同一張臨時圖**交差糊弄。
- **可暫借官方圖僅限原型驗證**；**正式／給玩家前必須獨立繪製**。
- 詳見 skill `custom-skill` 文首、`自創技能.md` §3.4／§3.5；狀態圖另見 `custom-skill-status-icon.mdc`。

## 自創技走「其他」分頁（慣例・必守）

本服 `FR_*`／授予技（學習書、combo）顯示在技能窗「**其他**」——**不是**初學者／1 轉／2 轉職業格。

| 正確 | **禁止** |
|------|----------|
| 學習書：`Flags.IsQuest: true`；InfoList **對齊裝備給技（勿 Type=Quest）** | 把 `FR_*` 塞進 `SkillTreeView` 的 `JT_*` |
| 客戶端：SkillID／SkillInfoList／SkillDescript／三套圖 | 為「讓玩家看得見」去改職業樹空格 |
| 顯示路徑與 combo 臨時技相同（已學且不在樹 →「其他」） | 抄急救加 `Type = "Quest"` |

### 書技重登「其他」空（主人確認・必守）

- **根因**：`SKILL_PERM_GRANT` 進 DB；重登若只送 `clif_skillinfoblock`（0x10f）、不送 `clif_addskill`（0x111）→此客戶端「其他」不顯示。裝備給技穿上走 `clif_addskill` 故看得見。
- **正確修法**：`clif.cpp` `clif_skillinfoblock` 結尾對 `SKILL_FLAG_PERM_GRANTED` **再** `clif_addskill`（已落地；勿刪）。
- **禁止**用 NPC／腳本刷新技能權宜（勿再加 `fr_skill_refresh` 類）。

- **血淚**：塞 `JT_MAGICIAN`→職業頁空白；SkillTreeView 須 CP950；**誤加 Type=Quest** 不符裝備給技範本（已修正 9505／9506）；DB 有／Alt+S 無→缺補送 0x111
- 詳見 skill `custom-skill` 文首★、`自創技能.md` §3.0

**禁止**：改官方技能數值假裝新技；未下令編譯／部署開服／發布。
