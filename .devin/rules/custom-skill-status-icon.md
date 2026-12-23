---
trigger: glob
glob: - src/map/skill.*
description: 自創技能有時效／SC 時必須配狀態欄圖示與倒數
source: .cursor/rules/custom-skill-status-icon.mdc
---

# 自創技能狀態欄圖示（必做）

凡自創技能有**持續時間**或 **SC 狀態**，必須配：

1. **獨立 EFST**（勿佔用官方 EDP／DARKCROW 等；已用 1450～1466，下一個建議 **1467**，以 `src/map/status.hpp` 為準）
2. 客戶端 **stateicon**（efstids／imginfo／info）＋`texture\effect\*.tga`
3. 有固定時限：說明含 **`%s`＋`COLOR_TIME` 倒數**；toggle 無時限：`haveTimeLimit=0` 仍要名稱／圖
4. **本招獨立繪製的狀態圖**（風格可辨識；**禁止**與其他 `FR_*` 共用同一張 tga／臨時圖交差）

**禁止**只靠背後 timer／SC 生效、狀態欄卻空白或借官方圖糊弄。  
**禁止**多招狀態列共用同一張 effect／臨時圖；可暫借官方 tga **僅限原型驗證**，正式／給玩家前必須獨立繪製（與技能欄 bmp 同規——見 `custom-skill.mdc`「技能／狀態圖必須獨立繪製」）。

完整流程：`.cursor/skills/custom-skill/SKILL.md`、`自創技能.md` §3.5。  
觸發「新增技能」時亦見 `.cursor/rules/custom-skill.mdc`。  
技能欄位置：自創／授予技走「**其他**」分頁（`IsQuest`＋SkillInfoList；**勿**掛 `JT_*`）——見 `custom-skill.mdc`／`自創技能.md` §3.0；與狀態列無關、勿混改 SkillTreeView。
