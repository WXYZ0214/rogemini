---
name: client-robe-crash
description: >-
  診斷／避免自由仙境披風（Costume_Garment／robe）因共用短版 .spr 蓋過 tro 完整 .act
  導致 RenderRobe 越界 0xc0000005 集體閃退（ExceptionInfo 尾 835、路徑長 47）。
  Use when 0xc0000005、集體閃退、freero 閃退、ExceptionInfo 835、RenderRobe、
  freero_ext、robe spr 張數、披風閃退、cherryfesribbon、20539、Y=-64、esi 0xffffffc0.
---

# 披風／robe 集體閃退（短版 spr）

完整檢查清單與製作流程見 **[costume-items](../costume-items/SKILL.md)**（專節「披風／robe GRF 張數錯配 → 集體閃退」）。  
案例：`record.md` 2026-12-01／12-02；清單警示：`服飾.md` **20539**。

## 立刻記得

1. **元兇**：優先於 `tro.grf` 的層（常為 `freero_ext.grf`／散檔）只塞**共用短版** `.spr`（無完整 `.act`）→ 蓋掉 tro 的完整 act＋各職 spr → act 高幀越界 → **`0xc0000005`**（看得見的人都當）。
2. **指紋**：路徑長 **47**；觸發幀／**Y=-64**（esi `0xffffffc0`）；尾 **835**；案例 **20539** ext **5** 張 vs tro **9** 張。
3. **修**：從優先層**刪短版共用 spr**（或改成與 act 同張數）；同步本機 `data\sprite\·Îºê\` 與 `D:\web_grf_out\web_data_*.grf`；**關 freero** 再換 live GRF；發布須含新 `freero_ext.grf`。
4. **掃**：`共用根 spr 張數 ＜ 職業 act 最大 sprIndex+1` → 高危。同型：**20525**、書包 **20575／20615／20616**、韓文舊披風若干。
5. **禁止**：未核對張數就把「只有共用 spr、無完整 act」塞進優先於 tro 的 GRF／散檔。

## 與另一條線

根 spr 幀已夠、但某些職業 `.act` 索引仍過高 → 另用 `updater/fix_robe_act_oob.py` clamp 後**合併進既有** `freero_ext.grf`。  
**禁止**在 `DATA.INI` 多插一格 `freero_robe_actfix.grf`：會觸發桌面 `HotKey.lua:135 MsgStrID nil`（見 `costume-items`「DATA.INI 多插一格」）。
