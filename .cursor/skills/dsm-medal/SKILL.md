---
name: dsm-medal
description: >-
  魔劍勳章 39501（掉落、holder、光環低 CPU、@dsm、護身符屬性）。Use when 魔劍、魔劍勳章、
  39501、Demon_Sword_Medal、DSM、@dsm、DSM_HOLDER、dsm_medal_onkill, or editing
  npc/custom/魔劍勳章.txt / autofarm_quest_board DSM hook.
---

# 魔劍勳章（39501）

## 核心檔

| 檔 | 用途 |
|----|------|
| `npc/custom/魔劍勳章.txt` | holder／光環／掉落／GM `@dsm`（NPC 名 **`DSM_Medal#ctrl`**） |
| `npc/custom/autofarm_quest_board.txt` | `OnNPCKillEvent` → `dsm_medal_onkill` |
| `db/import/item_db.yml` | **39501** `Demon_Sword_Medal`（Etc＋護身符 Script） |
| `db/import/item_properties.yml` | **IsAmuletItem**（背包即生效） |
| `自創.md` | 總冊 |

尚無獨立系統 MD；細節以 `record.md`「魔劍」列為準。

## 玩法摘要

- 掉落：非副本一般怪極低機率；全服鎖 `$DSM_LOCK_UNTIL`（約 8h）；已有 holder 不再掉
- 持有：`$DSM_HOLDER_*`；租借約 8h（`rentitem`）或永久
- 屬性：IsAmuletItem＋item Script（HP25%／SP10%／ALL+5）；**勿**每秒 `bonus_script`／recalc
- 光環：僅持有者 `addtimer`；範圍傷害腳本近似
- **光環傷害**：`S_AuraDmg` 用 **`unitdamage`**（附著玩家為 src → `status_damage` flag=0 → 正常 dmglog／掉寶／經驗／OnNPCKillEvent）。**禁止**改回 `unitkill`／裸 `setunitdata UMOB_HP`（致死無歸屬、禁掉寶）
- **綿綿島肉鴿**：`S_InRogue` 內跳過光環特效／傷害（掉落本就擋全部 instance）；野外保留（此排除勿刪）

## 低 CPU（必守）

定稿慣例（勿改回高頻）：

- 光環 tick **~1000ms**；特效 **651**（`EF_MAP_MAGICZONE2`）約每 **5s** 刷新
- **必先 `removespecialeffect2` 再 `specialeffect2`**（`S_AuraFx`）：客戶端對 651 只疊不加蓋，不 remove 會無限重層
- 失去持有：`S_ClearHolder`／`UnEquipScript` 也要 `removespecialeffect2 651`
- `mob_cap` 上限、`getareaunits`（禁全圖 `getmapunits`）
- 無人持有時不要狂跑光環 timer；掉落先 fail（holder／lock／instance）再 rand
- 檢查持有用 **`S_HasMedal`**（`rentalcountitem`＋bare `countitem`）；租借勿只靠 `countitem`

## GM

`@dsm status|give|clearlock|clearhold|sync`（以腳本實際選項為準）

- `@item 39501`：物可進背包，但未必登錄 holder／光環 → 用 `@dsm give` 或 `@dsm sync`
- 正式熱載順序建議：`reloaditemdb` → `@reloadnpcfile npc/custom/魔劍勳章.txt`（必要時再 reload autofarm_quest_board）

## 熱載／環境

- 測服可先改；正式須主人下令＋`prod-partial-sync`／`prod-hot-reload`
- **禁止**為魔劍跑全域 `@reloadscript`
- Big5：`npc-script-edit`；改完 `check_npc_encoding`＋`record.md`
