---
trigger: glob
glob: src/map/atcommand.cpp,db/import/item_db.yml,db/import-tmpl/item_db.yml,db/import/item_cash.yml,npc/custom/**,conf/groups.yml
description: GM 禁止產生 P點（商城點數）：新增會直接或間接給 P點的道具／NPC 時必須同步封鎖清單並重編
source: .cursor/rules/gm-no-cash.mdc
---

# GM 禁止產生 P點（主人 2026-10-10 定案；測服＋正式 map-server 已生效）

所有 GM 群組（含 99 `all_commands`）都**不能憑空產生** `#CASHPOINTS`／`#KAFRAPOINTS` 或「P點道具」。玩家取得 P點只能走正常管道（**儲值＝贊助專員 NPC**、活動／腳本獎勵、商城購買）。

## 已硬擋（`src/map/atcommand.cpp`，勿拆）

- `@cash`／`@points`（含別名、`#cash`、主控台 `admin:@cash`）整個停用
- `@set` 寫入 `#CASHPOINTS`、`#KAFRAPOINTS`、`#NEWBIE_BOX_GOT`、`#ONLINE_POINT`、`ONLINE_POINT`
- `@item`／`@item2`（含卡槽）／`@itembound*`／`@itemall`／`@itemmap`／`@rentitem`／`@produce`／`@setcard`／`#item` 給 P點道具；`@cloneequip` 略過
- 腳本 GM 指令：`線上積分.txt` `@opoint add` 停用、`set` 只能調低；`寄賣所.txt` `@consign add` 停用（該檔停用中，防 `@loadnpc`）

## 新增道具／NPC 時必做

| 情況 | 是否自動被擋 | 要做什麼 |
|---|---|---|
| 道具 Script 直接含 `#CASHPOINTS`／`#KAFRAPOINTS`／`F_NewbieBox` | 會（自動偵測腳本文字） | 確認即可 |
| **間接給 P點**：`callfunc` 其他函式、兌換 NPC 換點數券、箱子開出點數券／禮盒、集字兌換 | **不會** | 把道具 ID 加進 `atcommand_nocash_itemlist[]`（附註解）→ 主人同意後 `安全編譯.ps1` 重編 → 換 map-server |
| 新增 GM 用的腳本指令（`bindatcmd`）能加點數或加「可換 P點的積分」 | 不會 | **禁止**做 add／調高；只允許查詢／扣除 |

- 新增後同步：`GM指令清單.md`「GM 禁止產生 P點」清單、`自創.md`、`record.md`。
- 不要用 `atcommand "@item ..."` 在腳本裡發 P點道具（會被擋）；腳本發點用 `#CASHPOINTS += n` 或 `getitem`。
- 待主人決定（勿自行改）：贊助專員 GM 審核入帳、推文管理人發推廣寶石、`@midautumn`、`@loadnpc` 任意載檔、`@dpoint`／`@gpoint`。
