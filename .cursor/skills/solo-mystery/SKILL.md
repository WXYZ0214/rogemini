---
name: solo-mystery
description: >-
  單人秘境（instance Id 38、Zeny 進場／每日一次、貨幣 39500、無隊伍、層數公式）。Use when 單人秘境、
  秘境、Solo_Realm、39499、39500、SR_MaxF、#SR_Daily、秘境傳送員, or editing npc/custom/單人秘境.txt /
  instance_db 單人秘境.
---

# 單人秘境

## 核心檔

| 檔 | 用途 |
|----|------|
| `npc/custom/單人秘境.txt` | 入口／開本／結算（Big5） |
| `db/import/instance_db.yml` | Id **38**「單人秘境」、來源圖 `guild_vs2` |
| `db/import/item_db.yml` | **39500** 秘境貨幣；**39499** 入場券（**已停用**，僅留道具定義） |
| `自創.md` | 總冊 |

尚無專用系統 MD；以腳本＋`record.md`「單人秘境」為準。

## 玩法摘要

| 項目 | 規則 |
|------|------|
| 入口 | izlude **140,155**「秘境傳送員」——**必須對話確認**才進場 |
| 費用 | 每次進場扣 **`$@SRC_price` Zeny**（預設 **100000**＝原入場券等值；失敗不退） |
| 每日 | 帳號變數 **`#SR_Daily`**＝`gettime(DT_YYYYMMDD)`；成功進場寫入；一天 1 次 |
| 模式 | `instance_create(..., IM_CHAR)`；**禁止有隊伍**（進場前／場內 `getcharid(1)`） |
| 進度 | 角色 **`SR_MaxF`**＝最高通關；1～99 只能打 **MaxF+1**；**達 100 後可重複刷第 100 層**（非 101） |
| 時限 | 腳本約 **600s**（yml TimeLimit 略長） |
| 失敗 | 不扣層、**不退 Zeny**（建立／進場失敗會退費，與舊退票一致） |
| 通關 | 清小怪→層主→發 **39500**；公式 **`10 + 層*3`**（100 層＝310） |
| 數值 | 每層 HP／ATK 約 +5%（`setunitdata`）；`mf_nomobloot`／關 EXP |
| 掛機 | 進場 `autofarm_stop` |

**39499 入場券**：2026-11-28 起進場不再檢查／消耗；NPC「購買入場券」已關。道具仍在 `item_db`（Buy 10 萬），勿再開賣。持有者可於「秘境傳送員」選 **賣回入場券**，單張退 **`$@SRC_price`（10 萬）Zeny**（等價；可輸入數量／全部；有 Zeny 上限溢位檢查）。

## 熱載順序

1. `@reloaditemdb`（若改 39499／39500）
2. `@reloadinstancedb`（或 `admin:@reloadinstancedb`）
3. `@loadnpc`／`@reloadnpcfile npc/custom/單人秘境.txt`

正式：主人下令後局部同步＋主控台逐指令；**禁止** `@reloadscript`。

## 改腳本注意

- Big5：`npc-script-edit`
- 改經濟／層數公式須同步 `自創.md`＋`record.md`
- 第二期（兌換所、野外掉券等）未定案前勿擅自加
