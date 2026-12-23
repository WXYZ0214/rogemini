---
trigger: glob
glob: db/mob_db.yml,db/import/mob_db*.yml,db/import-tmpl/mob_db*.yml,tools/gen_boss_mvp_scale.py,conf/battle/monster.conf,conf/import/battle_conf.txt
description: BOSS／MVP 血量：mob_db_boss_mvp_scale.yml 自 2026-12-03 切 R 起未載入（維持不載）；不要重跑 gen_boss_mvp_scale.py、不要改 mvp_hp_rate
source: .cursor/rules/boss-mvp-hp.mdc
---

# BOSS／MVP 血量

- **現況（2026-12-22 主人定案：強度依照 rAthena 最新版本）**：`db/mob_db.yml` Footer 的 `# - Path: db/import/mob_db_boss_mvp_scale.yml` **維持註解、不載入**。官方 BOSS／MVP 一律用 `db/re/mob_db.yml` 原值（2026-12-22 已比對 rAthena master，HP／能力值／RES／MRES／經驗全部一致）。
- **為何不打開**：scale 檔是 Pre-Re 時代（2026-10-09，255 隻 ×2.6）的血量，打開會把 R 版官方王的 Hp 改回 Pre-Re 底 ×2.6（有的變弱、有的暴增），與 rAthena 對齊的原則衝突。scale 檔測服／正式 MD5 也不同（都沒載入，無影響）。**不要取消註解、不要刪檔**（保留作歷史）。
- **`mvp_hp_rate`／`monster_hp_rate` 維持 100**：全域倍率無法排除個別怪。
- **不要重跑 `tools/gen_boss_mvp_scale.py`**（舊流程，產生器與現檔不一致）。

## 要調整強度時

1. **自創怪**：寫 `db/import/mob_db.yml`（UTF-8、單一 BOM），數值直接填最終值，對齊同等級官方怪（見 `backup\怪物強度稽核_20261222.md`）。
2. **官方怪**：不要改官方 Id 的 mob_db（同 Id 常出現在多張圖／副本）。副本王要加強 → 在副本腳本出王後 `callfunc "F_FR_BossScale", <GID>, <世代4~6>`（`npc/custom/怪物強度縮放.txt`，`setunitdata` 只往上補 HP／ATK／DEF／MDEF／RES／MRES／等級到該世代下限）。
3. 腳本用 `setunitdata UMOB_MAXHP` 設 HP 的（綿綿島肉鴿、副本縮放）不受 mob_db 影響。
4. 生效：測服 `@reloadmobdb`／`@reloadnpcfile`；正式依 `prod-hot-reload.mdc`。場上已存在的怪保持舊值，重生後才是新值。
5. 寫 `record.md`；自創怪寫 `自創.md`。
