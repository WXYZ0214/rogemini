# VIP 系統

> 本文件整理 VIP 系統的資訊，包含歷史等級資料、功能權限、SQL 結構、設定檔與程式碼位置。
> **現行權限判斷採二分制**：有效限時或永久原 VIP4／VIP5 為 VIP；原 VIP1～3 及普通玩家視為一般玩家。伺服器與 NPC 的有效等級 helper 會把一般玩家正規化為 3、有效 VIP4+ 正規化為 5，因此權限判斷統一採 `>= 4`。下方分級表為舊制歷史參照，不代表現行的帳號分組。

---

## 一、VIP 等級與功能權限

### 戰鬥功能

| 功能 | VIP 1 | VIP 2 | VIP 3 | VIP 4 | VIP 5 |
|------|:-----:|:-----:|:-----:|:-----:|:-----:|
| 自動練功（掛機） | ✅ | ✅ | ✅ | ✅ | ✅ |
| 攻擊技能設定 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 自動輔助技能 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 自動補品（HP/SP） | ✅ | ✅ | ✅ | ✅ | ✅ |
| **自動輔助道具**（料理／覺醒等，buff 消失再喝） | ✅ | ✅ | ✅ | ✅ | ✅ |
| 自動拾取設定 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 購買箭矢 / 自動補箭 | ✅ | ✅ | ✅ | ✅ | ✅ |

### 便利功能

| 功能 | VIP 1 | VIP 2 | VIP 3 | VIP 4 | VIP 5 |
|------|:-----:|:-----:|:-----:|:-----:|:-----:|
| 隨身管家道具 (31000) | ✅ | ✅ | ✅ | ✅ | ✅ |
| 無限道具登入補發 | ✅ | ✅ | ✅ | ✅ | ✅ |
| 查看地圖魔物資訊 | ✅ | ✅ | ✅ | ✅ | ✅ |
| **無怪自動傳送**（無限蒼蠅翅膀，可開關；最短 3 秒） | ✅ | ✅ | ✅ | ✅ | ✅ |
| **緊急逃跑**（HP 低於 X%／被 X 隻圍攻自動飛翅，可設定） | ❌ | ❌ | ✅ | ✅ | ✅ |
| **遇指定怪逃離**（蒼蠅翅膀，可開關＋名單） | ❌ | ❌ | ✅ | ✅ | ✅ |
| **只打指定怪**（白名單，可開關＋名單） | ❌ | ❌ | ❌ | ✅ | ✅ |
| **不打指定怪**（黑名單，可開關＋名單） | ❌ | ❌ | ❌ | ❌ | ✅ |
| **捨取入倉庫**（掛機；僅通過自動拾取篩選者，可開關，預設關；現行 VIP4+） | ❌ | ❌ | ❌ | ❌ | ✅ |
| **遠程倉庫**（管家／`@autofarm storage`；現行僅 VIP4+） | ❌ | ❌ | ✅ | ✅ | ✅ |
| **個人倉庫 Stor3**（`個人倉庫.txt`；Stor1／Stor2 全員免費；VIP 到期物品保留，再達 VIP3 可取回） | ❌ | ❌ | ✅ | ✅ | ✅ |
| **輔助 NPC buff 免費** | ❌ | ❌ | ✅ | ✅ | ✅ |

### 角色數值加成

| 加成 | VIP 1 | VIP 2 | VIP 3 | VIP 4 | VIP 5 |
|------|:-----:|:-----:|:-----:|:-----:|:-----:|
| 負重（常駐） | ❌ | +500 | +1000 | +1000 | +2000 |
| MHP +10%（常駐） | ❌ | ❌ | ✅ | ✅ | ✅ |
| Aspd +1（常駐） | ❌ | ❌ | ❌ | ✅ | ✅ |
| ALL +1（常駐） | ❌ | ❌ | ❌ | ❌ | ✅ |
| 箭矢／子彈不消耗（常駐） | ❌ | ❌ | ❌ | ❌ | ✅ |
| **掛機額外** 法系詠唱 | — | — | −30% | −40% | −50% |
| **掛機額外** 近戰／遠程 Aspd | — | — | +1 | +2 | +3 |
| **掛機額外** 近戰／遠程 Atk | — | — | — | +50 | +100 |
| **掛機額外** 自動天賜＋加速 Lv10 | ❌ | ❌ | ❌ | ✅ | ✅ |
| **掛機額外** 自動聖母＋天擊 | ❌ | ❌ | ❌ | ❌ | ✅ |
| **掛機自動召喚傭兵（免費）** | 1965 狂暴野貓 | 2060 愛麗絲女僕 | 6026 弓手 Lv10 | 2058 擬態怪 | 1967 闇●劍士 |
| **停止掛機自動清除傭兵** | ✅ | ✅ | ✅ | ✅ | ✅ |

> 法系：法師／巫師／賢者／靈魂連結者／服事／祭司／忍者及其轉生／寶寶職（**不含**武僧／拳聖）。  
> 近戰／遠程：非法系職（含弓手等）；掛機額外 Aspd／Atk 與 VIP4／5 常駐 Aspd +1 **可疊加**（例：VIP4 掛機近戰＝常駐 +1＋額外 +2）。  
> **常駐**：負重、MHP、VIP4／5 Aspd +1、VIP5 ALL +1、VIP5 不耗箭矢／子彈、Buff 免費（腳本）—**不需**開自動練功。  
> **微風恐懼（RA_FEARBREEZE）連射額外箭**（2026-11-21）：官方另路 `pc_delitem`，已補 `pc_is_vip` 免耗（與 `battle_consume_ammo` 同條件＝有效 VIP／`>=4` 正規化）；需編譯 map。普通玩家仍扣額外箭。  
> **VIP 機甲匠免燃料**（2026-12-13，**待主人說「編譯」**）：VIP（`pc_is_vip`，永久／限時皆算）且已騎乘魔導戰甲時，技能需求的 `Magic_Gear_Fuel`（魔導戰甲燃料 6146）免檢查、免扣除，無燃料也能施放；改動在 `skill.cpp` `skill_get_requirement()`。普通玩家仍照常消耗燃料；VIP 到期後下次施放即恢復需求。  
> **僅掛機中**：詠唱縮減／近戰遠程 Aspd・Atk、天賜／加速／聖母／天擊；結束掛機強制清狀態並重算數值。  
> **已移除**：VIP5 掛機移速 +50%（舊規格作廢）。  
> **掛機自動召喚傭兵**（VIP1～5 各級不同，免消耗）；**停止掛機**會**自動清除傭兵**並強制清除天賜等狀態。換裝／開關掛機會重算數值加成。  
> **重登不會自動開掛機**，也不應保留 VIP 掛機傭兵。若契約殘留導致重登傭兵還在，登入腳本會清掉上述五種 VIP 傭兵 class（`OnPCMerCallExpress`／`OnVipMercLoginPurge`）。用同 class 召喚書雇的傭兵若剛好在登入 8 秒內載入也會被清——極少見。

### 掛機經驗值與道具掉落倍率

| VIP 等級 | 倍率 |
|:--------:|:----:|
| VIP 1 | 70% |
| VIP 2 | 80% |
| VIP 3 | 90% |
| VIP 4 | 100% |
| VIP 5 | 120% |

> 影響範圍：基礎等級經驗、職業等級經驗、道具掉落率  
> 手動打怪（非掛機）不受影響，固定 100%

### 每日自動練功時數

只限制「自動練功」，不限制自動輔助。同帳號多角色共用。

跨日刷新：剩餘低於每日額度時補回額度；剩餘高於額度時原封不動保留。掛機任務看板可加時，**總剩餘不得超過 12 小時**。

範例（VIP3 每日基礎 8 小時）：剩餘 8+2=10 → 隔天若低於 8 則補回 8；任務每次 +1／+2 小時，每日最多 20 次。

| VIP 等級 | 每日基礎刷新 |
|:--------:|:------------:|
| VIP 1 | 3 小時 |
| VIP 2 | 5 小時 |
| VIP 3 | 8 小時 |
| VIP 4 | 12 小時 |
| VIP 5 | **不限制**（0） |

**硬上限**：所有 VIP 剩餘掛機時間最高 **12 小時**（`autofarm_max_remain_hours`）。

### 掛機任務看板（加時任務，與 VIP 經驗任務分開）

- NPC：普隆特拉「掛機任務看板」；隨身管家選單亦可進入
- 每日最多完成 **20 次**（帳號計次）；簡單任務 **+1 小時**、費時或較難任務 **+2 小時**（加至帳號共用掛機池）
- 每次對話 **五選一** 隨機抽任務再接取
- 30 種任務（運送／拜訪／打怪／蒐集），同任務當日不可重複
- 腳本：`npc/custom/autofarm_quest_board.txt`

任務加時（須有角色在線操作；**加的是帳號共用池**）：`autofarm_addtime <秒數>, getcharid(0);`

### 功能說明

**VIP 1（基本）**：
- 自動練功全部基礎功能（掛機打怪、輔助技能、補品、**輔助道具**、攻擊技能、拾取、補箭）
- **掛機中**自動召喚 **1965 狂暴野貓**（同 12300，免消耗）；停止掛機自動清除
- 無怪自動傳送（可自行開關秒數，最短 **3** 秒；需持有無限蒼蠅翅膀 39004）
- **死亡立刻關閉自動練功**並停止扣時數；復活後需手動再開
- 登入自動補發隨身管家(31000)、無限翅膀、無限紅水
- 無限道具使用扣原價 100% Zeny
- 掛機經驗值 70%

**VIP 2（進階）**：
- 以上全部功能
- **掛機中**自動召喚 **2060 愛麗絲女僕**（同 12278，免消耗）；停止掛機自動清除
- 角色負重 +500
- 無限道具使用只扣原價 50% Zeny
- 掛機經驗值 80%

**VIP 3（高級）**：
- 以上全部功能
- **掛機中**自動召喚 **6026 弓傭兵 Lv10**（免消耗）；停止掛機自動清除
- 遠程倉庫：掛機中不用回城就能存取倉庫
- **緊急逃跑**：隨身管家「緊急逃跑設定(VIP3+)」可分別設定「HP 低於 X%」（預設 20，0=關）與「被 X 隻怪物圍攻／鎖定」（預設 3，0=關）；任一達標 → 自動飛翅；成功後 **3 秒 CD**（與無怪傳送／指定怪逃離共用）。V1／V2 選單提示需 V3+，C++ 亦不觸發
- 輔助 NPC buff 免費（天使之障壁、聖母之祈福、天使之擊）
- **遇指定怪逃離**：掛機搜尋範圍內出現名單怪物 → 蒼蠅翅膀逃離（優先 39004，否則 601）；名單與開關見隨身管家
- 無限道具使用扣原價 **25%** Zeny（翅膀 39004／39005 自 2026-09-04 起全員免費）
- **常駐**：MHP +10%；負重 +1000；Buff 免費
- **掛機額外**：法系詠唱 −30%；近戰／遠程 Aspd +1
- 掛機經驗值 90%

**VIP 4（儲值）**：
- 以上全部功能
- **掛機中**自動召喚 **2058 擬態怪**（同 12276，免消耗）；停止掛機自動清除
- **只打指定怪**（白名單）：隨身管家 →「只打指定怪(VIP4+)」；名單請新增後**開啟功能**；名稱／ID 會存成怪物 ID（避免 C++ 解析失敗靜默失效）；掛機中改名單會 `autofarm_reload`，否則下次開掛機生效；可與 VIP5 黑名單併用
- 無限道具免費
- **常駐**：負重 +1000；MHP +10%；Aspd +1；Buff 免費
- **掛機額外**：法系詠唱 −40%；近戰／遠程 Aspd +2、Atk +50；自動天賜＋加速 Lv.10（結束掛機強制清除）
- 掛機經驗值 100%

**VIP 5（儲值）**：
- 以上全部功能
- **掛機中**自動召喚 **1967 闇●劍士**（同 12302，免消耗）；停止掛機自動清除
- **不打指定怪**（黑名單）：掛機跳過名單中的怪物
- **捨取入倉庫**（可開關，預設關）：掛機中，僅對「自動拾取設定」通過篩選（掉率％／指定類型／指定道具）原本會進背包的道具改入個人倉庫；未通過仍掉地上。變數 `autofarm_loot_storage`；倉庫滿則退回原拾取並偶爾提示。**不是**整包怪掉落都進倉。
- **常駐**：ALL +1；負重 +2000；MHP +10%；Aspd +1；Buff 免費；箭矢／子彈不消耗
- **掛機額外**：法系詠唱 −50%；近戰／遠程 Aspd +3、Atk +100；自動天賜、加速、聖母之祈福、天使之擊（結束掛機強制清除）
- 掛機經驗值 120%；**每日掛機不限制**（`autofarm_daily_hours_vip5: 0`）

### 無限道具 VIP 費用

| 道具 | ID | 原價 | VIP1 | VIP2 | VIP3 | VIP4+ |
|------|-----|------|------|------|------|-------|
| 無限紅色藥水 | 39001 | 50z | 50z | 25z | 12z | 免費 |
| 無限赤色藥水 | 39002 | 200z | 200z | 100z | 50z | 免費 |
| 無限白色藥水 | 39003 | 1200z | 1200z | 600z | 300z | 免費 |
| 無限蒼蠅翅膀 | 39004 | — | 免費（不扣 Zeny） | 同左 | 同左 | 同左 |
| 無限蝴蝶翅膀 | 39005 | — | 免費（不扣 Zeny） | 同左 | 同左 | 同左 |
| 無限葡萄 | 39012 | 500z（固定） | 500z | 500z | 500z | 500z |

> 藥水／葡萄 Zeny 不足時無法使用，會提示「Zeny 不足」；翅膀 39004／39005 自 2026-09-04 起全員免費  
> 2026-10-11 起 39003／39009／39012 **無交易限制**（可交易／丟／賣 NPC〔0z〕／推車擺攤／個人＋公會倉／郵寄／拍賣）  
> 39012 無限葡萄**不**吃 VIP 折扣，每次固定 500z；獨立 CD 3 秒；效果同葡萄汁 SP 15～25  
> 道具類型已從 Healing 改為 Delayconsume，真正無限使用不消耗  
> 無怪自動傳送走 `pc_randomwarp`，不扣翅膀 Zeny（仍須持有 39004）

---

## 二、VIP 等級升級方式

| 升級方式 | 說明 |
|----------|------|
| **每日任務** | 每日隨機一種任務（打怪或蒐集），完成獲得 10 點 VIP 經驗值；**每日最多完成／領獎 3 次（全免費）**，滿 3 次後不可再接／重抽（不依 VIP 等級） |
| **論壇推文獎勵箱**（39011） | **2026-11-16**：改為 **1,000,000 Zeny＋VIP卡(7天)×1**（舊 VIP 經驗停用；詳 `VIP經驗替代補償.md`） |
| **儲值** | 管理員直接 SQL 設定 VIP 等級 |

> 現金點入帳申請／審核／分帳結清／**累積階段獎勵**見 **`贊助專員.md`**。**現行（2026-11-18 已上線）**：單筆滿額改**達檔一併領較低檔**（例 5000＝1000＋3000＋5000）；單筆不再送永久 VIP；永久只走累儲 **6000**（＋暫留 10000／20000）；累儲 6000 送終生 VIP（已永久→6228／6232）。詳見 `贊助專員.md`／`儲值滿額禮_定案.md`。預設 1 元＝1 `#CASHPOINTS`。

### 每日任務詳細

每天隨機抽一種任務類型：

| 類型 | 內容 | 完成方式 |
|:----:|------|----------|
| 打怪 | 擊殺指定怪物 50 隻 | 自動計數，打完自動發獎勵 |
| 蒐集 | 蒐集指定道具 10 個 | 回 NPC 繳交完成 |

**怪物依玩家等級分5段選擇**：

| 等級 | 怪物清單 |
|------|----------|
| 1-20 | 波利、露娜、蒼蠅、羅達蛙、綿蟲 |
| 21-40 | 殭屍、鋼鐵蒼蠅、浣熊、大嘴鳥、妖猴 |
| 41-60 | 骷髏士兵、女鬼、僵尸、獸人殭屍、老樹精 |
| 61-80 | 萊得、卡力茲、夢魘、芭蕉、南瓜先生 |
| 81-99 | 阿努比斯(1098)、牛頭人(1149)、深淵騎士(1219)、愛麗絲女僕(1275)、死靈惡鬼(1291)（**池內無 Boss／MVP**；已移除法老王1157、血腥騎士1268、鐵劍1203） |

**蒐集道具依玩家等級分5段選擇**（常見掉落物；**不含僅 MVP 掉落物**）：

| 等級 | 道具清單 |
|------|----------|
| 1-20 | 果凍(909)、毛(914)、鳥羽(916)、貝殼(935)、浣熊葉(945) |
| 21-40 | 黏液(938)、不死心臟(929)、骨頭(932)、獸牙(922)、蛇鱗(926) |
| 41-60 | 爛繃帶(930)、龍鱗(1036)、墨汁(1024)、小惡角(1038)、蟲腿(1042) |
| 61-80 | 小惡角(1038)、小惡翼(1039)、妖精鬚(1040)、狗妖角(1021)、九尾(1022) |
| 81-99 | 小惡翼(1039)、九尾(1022)、透明布(1059)、恐怖的嘴(958)、燈籠(1041)（已移除英雄證968／虎紋1029／虎皮1030：僅獸人英雄・獸人酋長・虎王掉落） |

> NPC 位置：prontera,148,161,4「VIP 每日任務員」（附聊天室顯示）
> 腳本位置：`npc/custom/vip_daily_quest.txt`
> 經驗寫入：`pandas_vip_exp.vip_exp`（**不是**腳本變數 `#vip_exp`）；打怪最後一擊／蒐集繳交時以 SQL `vip_exp = vip_exp + 10` 與 `quest_progress` 同句更新。
> 次數：帳號變數 `#vip_dq_done`／`#vip_dq_done_ymd`（跨日歸零）；每日最多完成 3 次，全免費。完成後可「免費接取下一任務」；進行中可「放棄並免費重抽」（皆須今日已完成 < 3）。重抽／接下一輪會清 `daily_quest_date` 並可立刻接新任務。滿 3 次後選項消失並提示已達上限。
> **勿與「掛機任務看板」搞混**：看板只加帳號掛機時數，**不給** VIP 經驗。終生 VIP 3 以上無法再靠每日任務升級（NPC 僅可查看經驗）。
> **限時 VIP 相容**：任務接取門檻與升級進度依玩家**終生等級**（`vip_base_level`）判定。即使目前掛著商城限時 VIP4 或 VIP5 卡，只要終生等級為 1 或 2，仍可正常接取任務並累積經驗；升級透過 `set_vip_lifetime` 提升終生等級，**不影響**進行中的限時 VIP 特權與到期時間。

### 升級門檻

| VIP 等級 | 所需經驗值 | 每日任務天數 |
|:--------:|:----------:|:------------:|
| VIP 1 → 2 | 300 點 | 30 天 |
| VIP 2 → 3 | 1500 點 | 150 天 |
| VIP 3 → 4 | 任務無法升級 | 僅限儲值 |
| VIP 4 → 5 | 任務無法升級 | 僅限儲值 |

> VIP 3 為每日任務升級上限，VIP 4/5 僅能透過儲值由管理員設定。

---

## 三、SQL 結構

### 資料表：`pandas_vip_level`

檔案位置：`sql-files/pandas_vip_level.sql`

```sql
CREATE TABLE IF NOT EXISTS `pandas_vip_level` (
  `account_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `vip_level` TINYINT UNSIGNED NOT NULL DEFAULT 1,
  `vip_base_level` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '終生／到期回到的等級（最低1）',
  `vip_expire` INT UNSIGNED NULL DEFAULT NULL COMMENT 'Unix 到期時間；NULL=無限時（純終生）',
  PRIMARY KEY (`account_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

遷移腳本：`sql-files/vip_temp_expire.sql`（`ALTER TABLE` 加欄＋既有列回填）。

| 欄位 | 用途 |
|------|------|
| `vip_level` | 目前生效等級（限時中＝限時等級；否則＝終生） |
| `vip_base_level` | 終生等級；限時到期後回到此值（最低 1，本服無 VIP0） |
| `vip_expire` | Unix 到期時間；`NULL`＝無限時（純終生） |

> **共用 DB 警告**：開服與 Pandas 共用同一 MySQL。欄位變更後正式服結構已變，但**正式服腳本／道具尚未同步前，勿對正式玩家發放限時 VIP 卡**。

### 資料表：`pandas_vip_exp`

檔案位置：`sql-files/pandas_vip_exp.sql`

```sql
CREATE TABLE IF NOT EXISTS `pandas_vip_exp` (
  `account_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `vip_exp` INT UNSIGNED NOT NULL DEFAULT 0,
  `daily_quest_date` DATE NULL DEFAULT NULL,
  `daily_quest_kills` INT UNSIGNED NOT NULL DEFAULT 0,
  `quest_type` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0=無 1=打怪 2=蒐集',
  `quest_target` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '怪物ID或道具ID',
  `quest_required` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '所需數量',
  `quest_progress` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '目前進度',
  PRIMARY KEY (`account_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

**欄位說明**：

| 欄位 | 用途 |
|------|------|
| `vip_exp` | VIP 經驗值累計 |
| `daily_quest_date` | 今日任務日期（NULL=未接取） |
| `daily_quest_kills` | 舊欄位（保留相容） |
| `quest_type` | 任務類型：0=無、1=打怪、2=蒐集 |
| `quest_target` | 目標ID：怪物ID（quest_type=1）或道具ID（quest_type=2） |
| `quest_required` | 所需數量（打怪=50，蒐集=10） |
| `quest_progress` | 目前進度 |

### 設定 VIP 等級

```sql
-- 設定帳號 2000006 為 VIP 等級 3
INSERT INTO `pandas_vip_level` (`account_id`, `vip_level`) VALUES (2000006, 3)
ON DUPLICATE KEY UPDATE `vip_level` = 3;

-- 查詢所有 VIP 玩家
SELECT * FROM `pandas_vip_level` WHERE `vip_level` > 0;

-- 移除 VIP
DELETE FROM `pandas_vip_level` WHERE `account_id` = 2000006;
```

---

## 三、設定檔

### 經驗值倍率

檔案位置：`conf/battle/pandas.conf` 第 568-575 行

```
// 掛機自動練功時，各 VIP 等級的經驗值與道具掉落倍率 (百分比)
// 100 = 正常, 70 = 減為 70%, 120 = 增為 120%
// 影響: 基礎等級經驗、職業等級經驗、道具掉落率
// 範圍: 0~200
autofarm_exp_rate_vip1: 70
autofarm_exp_rate_vip2: 80
autofarm_exp_rate_vip3: 90
autofarm_exp_rate_vip4: 100
autofarm_exp_rate_vip5: 120

// 每日自動練功時數 (小時, 0=不限制)
autofarm_daily_hours_vip1: 3
autofarm_daily_hours_vip2: 5
autofarm_daily_hours_vip3: 8
autofarm_daily_hours_vip4: 12
autofarm_daily_hours_vip5: 0
```

### VIP_ENABLE 編譯開關

- 如果編譯時定義了 `VIP_ENABLE`，使用 rAthena 內建的 `pc_isvip(sd)` 判定 VIP 有效期限
- 如果未定義 `VIP_ENABLE`（目前狀態），從 `pandas_vip_level` SQL 表查詢等級
- 目前專案未定義 `VIP_ENABLE`，完全依賴 SQL 表

---

## 四、程式碼位置

### C++ 端

| 檔案 | 函數/位置 | 說明 |
|------|----------|------|
| `src/map/pc.cpp` | `pc_autofarm_get_vip_level()` / `pc_is_vip()` | 有效 VIP4+ 正規化為 5、一般玩家為 3；VIP 門檻統一 `>= 4`（含快取） |
| `src/map/pc.cpp` | `pc_afui_status_line()` / `pc_afui_cfg_extra()` | 懸浮窗狀態與 LF/LO/LS 名單的 `vip=` 欄位使用布林值：0 一般玩家、1 VIP |
| `src/map/pc.cpp` | `pc_autofarm_start()` | 啟動時檢查 VIP >= 1 |
| `src/map/pc.cpp` | `pc_autofarm_timer()` | 定時器中檢查 VIP（VIP_ENABLE 時） |
| `src/map/pc.cpp` 第 8889-8898 行 | 經驗值倍率 | 依 VIP 等級調整掛機經驗 |
| `src/map/pc.hpp` | `s_pandas.cached_vip_level` | VIP 等級快取欄位 |
| `src/map/atcommand.cpp` | `@autofarm storage` | 遠程開倉僅 VIP4+；一般玩家收到權限提示 |

### NPC 腳本端

| 檔案 | 函數/位置 | 說明 |
|------|----------|------|
| `npc/custom/vip_autofarm.txt` | `get_vip_level()` | 腳本端查詢 VIP 等級（每次查 SQL） |
| `npc/custom/vip_autofarm.txt` | OnPCLoginEvent | 登入時設定 `@vip_level` 臨時變數 |
| `db/import/item_db.yml` | 39001~39003／39004~39005 腳本 | 藥水用 `@vip_level` 分級扣 Zeny；翅膀免費不扣錢 |
| `npc/custom/vip_autofarm.txt` | `vip_autofarm_menu()` | 主選單入口（VIP < 1 擋住） |
| `npc/custom/vip_autofarm.txt` | `gm_set_char_vip()` | GM 依角色ID**或角色名稱**調整帳號 VIP（1～5），寫入 `gm_tool_log` |
| `npc/custom/vip_autofarm.txt` | `autofarm_storage()` | 遠程倉庫僅 VIP4+ 可用；一般玩家收到權限提示。選單含一般倉庫＋Stor1～Stor3 |
| `npc/custom/個人倉庫.txt` | 個人倉庫管理員（prontera 142,179；2026-10-11 由 153,211 移來） | Stor3 用 `get_vip_level` 判斷 VIP < 3 擋住（租用 VIP 也算）；不刪物品 |
| `npc/custom/vip_autofarm.txt` | `autofarm_teleport_menu()` | 無怪自動傳送（VIP >= 1；最短 3 秒） |
| `npc/custom/vip_autofarm.txt` | `autofarm_escape_menu()` | 緊急逃跑：HP 低於 X%／被 X 隻圍攻；一般玩家亦可用（有效等級 3+） |
| `npc/custom/vip_autofarm.txt` | `autofarm_flee_menu()` | 遇指定怪逃離（一般玩家亦可用；有效等級 3+） |
| `npc/custom/vip_autofarm.txt` | `autofarm_only_menu()` | 只打指定怪白名單（VIP >= 4） |
| `npc/custom/vip_autofarm.txt` | `autofarm_skip_menu()` | 不打指定怪黑名單（現行 VIP4+） |
| `npc/custom/vip_autofarm.txt` | `autofarm_loot_storage_menu()` | 捨取入倉庫開關（現行 VIP4+；變數 `autofarm_loot_storage`） |
| `npc/custom/vip_autofarm.txt` | `autofarm_login_init` | 登入時補發隨身管家 |
| `npc/custom/vip_daily_quest.txt` | VIP 每日任務員 | 每日隨機任務（打怪/蒐集）、VIP 經驗值發放、自動升級 |
| `npc/custom/vip_daily_quest.txt` | `vip_daily_quest_onkill()` | 打怪任務進度；由 `掛機任務擊殺計數` 單一 OnNPCKillEvent 呼叫（避免佇列滿） |
| `npc/custom/vip_daily_quest.txt` | `vip_exp_item_use()` | 39011 論壇推文獎勵箱使用函數 |
| `npc/custom/assistant_prontera.txt` | 輔助人員 | VIP3+ buff 免費 |

### GM 指令（需 VIP_ENABLE）

| 指令 | 功能 |
|------|------|
| `@vip` | VIP 管理 |
| `@showrate` | 顯示 VIP 倍率 |

> 註：目前專案未定義 `VIP_ENABLE`，這些 GM 指令不可用。

---

## 五、VIP 等級快取機制

### C++ 端快取

`pc_autofarm_get_vip_level()` 每次呼叫都做 SQL 查詢會有效能問題，因此使用快取：

```
快取欄位：sd->pandas.cached_vip_level
初始值：-1（未讀取）
有效值：0（無 VIP）或 1~99（VIP 等級）
```

- `pc_autofarm_start()` 時重置為 -1（強制重新查詢）
- `pc_autofarm_stop()` 時重置為 -1
- 首次查詢後快取，之後直接回傳快取值
- **即時刷新**：腳本指令 `refresh_pandas_vip` 會將快取清為 -1、同步 `@vip_level`、並 `status_calc_pc`（常駐負重／MHP／ASPD 等立刻重算）；掛機中另 `autofarm_reload` 設定並刷新／清除 VIP4/5 狀態

### 腳本指令 `refresh_pandas_vip`

| 項目 | 說明 |
|------|------|
| 用法 | `refresh_pandas_vip;`（作用於當前附著角色；GM 對他人請先 `attachrid`） |
| 實作 | `src/map/script.cpp`（`Pandas_AutoFarming_System`） |
| 呼叫時機 | 限時卡使用成功、登入到期降級、GM 調級、累積贊助階段獎／禮包升等、每日任務／經驗箱升級、`get_vip_level` 偵測到期還原時、登入初始化 |
| 輔助函式 | `F_VipApplyNow`（`vip_autofarm.txt`）：先 `get_vip_level` 再 `refresh_pandas_vip` |

> **無需重登**：上述路徑已拿掉「請重登」提示。改 `src` 後需**重新編譯 map-server** 才有此指令；未編譯前 `@reloadscript` 會因未知指令失敗。

### 腳本端臨時變數 `@vip_level`

C++ 快取只有掛機時使用，一般道具腳本無法存取。為了避免無限道具每次使用都查 SQL，在登入時查一次 VIP 等級存到臨時變數：

**設定位置**：`npc/custom/vip_autofarm.txt` OnPCLoginEvent
```
.@vip = callfunc("get_vip_level");  // 查一次 SQL
@vip_level = .@vip;                 // 存到臨時角色變數
```

**使用位置**：`db/import/item_db.yml` 無限藥水腳本（39001~39003）；翅膀 39004／39005 已改免費、不再讀 VIP 價格
```
.@vip = @vip_level;  // 讀臨時變數，零 SQL 查詢
```

**變數特性**：

| 項目 | 說明 |
|------|------|
| 類型 | `@` 臨時角色變數 |
| 存活時間 | 角色在線期間，斷線後消失 |
| 儲存位置 | map-server 記憶體 |
| 記憶體佔用 | 每人 8 bytes × 800 人 = 6.4 KB |
| 更新時機 | 登入、以及 `refresh_pandas_vip`／VIP 等級寫入成功時 |

**為什麼不用永久變數 `#`？**
- `#` 變數會存到 SQL，管理員改 VIP 等級後玩家要重新登入才更新
- `@` 變數斷線就消失，下次登入自動重新查詢，確保即時性

**效能對比**：

| | 改前（callfunc） | 改後（@vip_level） |
|---|---|---|
| 每次用道具 | 1 次 SQL 查詢 | 0 次（讀記憶體） |
| 800人掛機每秒用藥 | ~800 次 SQL | 0 次 SQL |
| 登入時 | 1 次 SQL | 1 次 SQL（不變） |

---

## 六、相關文件

| 文件 | 內容 |
|------|------|
| `自動練功系統.md` | 自動練功系統完整技術文件（含 VIP 設計評估） |
| `專案導覽.md` | 專案概述與 VIP SQL 表結構 |
| `record.md` | VIP 相關修改記錄 |
| `GM指令清單.md` | VIP 相關 GM 指令 |
| `npc/custom/vip_autofarm.txt` | VIP 自動練功 NPC 腳本（完整功能實作） |
| `sql-files/pandas_vip_level.sql` | VIP 等級表 SQL |

---



---

## 七、限時 VIP 卡（39092～39097）

> 道具／腳本／現金商城：測服＋開服已同步。共用 DB 結構已 ALTER。  
> **交叉**：介紹獎勵／引薦禮達標獎會郵件發送 `39095`（直推）／`39092`（間推），見 `介紹獎勵_企劃.md`。

### 道具一覽（可交易）

| ID | 名稱 | AegisName | 效果 |
|----|------|-----------|------|
| 39092 | 限時VIP4卡(7天) | VIP4_Temp_7D | 限時 VIP4 ×7 天 |
| 39093 | 限時VIP4卡(14天) | VIP4_Temp_14D | 限時 VIP4 ×14 天 |
| 39094 | 限時VIP4卡(30天) | VIP4_Temp_30D | 限時 VIP4 ×30 天 |
| 39095 | 限時VIP5卡(7天) | VIP5_Temp_7D | 限時 VIP5 ×7 天 |
| 39096 | 限時VIP5卡(14天) | VIP5_Temp_14D | 限時 VIP5 ×14 天 |
| 39097 | 限時VIP5卡(30天) | VIP5_Temp_30D | 限時 VIP5 ×30 天 |

### 現金商城價目（`db/import/item_cash.yml`）

單位：`#CASHPOINTS`（P 點）。分頁：**Hot**＋**New**（雙端相同）。生效：`@reloaditemdb`。

> **2026-11-07**：全品由 2026-09-23 的基準×2 改為基準×1.1（例 100→110）；**限時 VIP 卡**與**商城點數券**售價不變。見 `record.md`。
> **歷史**：2026-09-23 商城全品×2 **不套用**於限時 VIP 卡。

| ID | AegisName | 價格 |
|----|-----------|------|
| 39092 | VIP4_Temp_7D | 150 |
| 39093 | VIP4_Temp_14D | 280 |
| 39094 | VIP4_Temp_30D | 500 |
| 39095 | VIP5_Temp_7D | 500 |
| 39096 | VIP5_Temp_14D | 980 |
| 39097 | VIP5_Temp_30D | 1450 |

### 使用規則

1. **限時等級必須 > 終生等級**（`vip_base_level`；無進行中限時時終生＝目前 `vip_level`）才可用。例：終生 V4 不能用限時 V4；終生 V5 全禁用限時卡。
2. **限時有效期內**（`vip_expire` > now）**不能再使用**任何限時卡。
3. 到期後 `vip_level = max(vip_base_level, 1)`，`vip_expire = NULL`；本服**最低 V1、沒有 0**。
4. 無較高終生時，到期回 **V1**。

### 腳本位置

| 檔案 | 說明 |
|------|------|
| `npc/custom/限時VIP卡.txt` | `vip_temp_card_use`／`set_vip_lifetime`／登入到期檢查 |
| `npc/custom/vip_autofarm.txt` | `get_vip_level` 讀取時若已到期會自動降回終生 |
| `db/import/item_db.yml` | 39092～39097 Usable → callfunc |
| `db/import/item_cash.yml` | 39092～39097 上架 Hot＋New（測服＋開服） |

### 測試方式（測服）

1. `@reloadscript` + `@reloaditemdb`
2. 重開本機 `freero.exe`（iteminfo 已改；客戶端說明已發布）
3. 將帳號終生設為 VIP1（管家 GM 調整 VIP，或 SQL）
4. `@item 39092`（或 39093～39097）→ 雙擊使用 → 應變 VIP4／5（已可即時生效，視 map 是否已編譯 `refresh_pandas_vip`）
5. 再使用另一張限時卡應被拒絕並退還
6. SQL 把 `vip_expire` 改成過去時間後重登 → 應回到終生等級並提示
7. 商城：開現金商城看 Hot／New 是否有六張卡且價格正確

### 客戶端

- `自由仙境\System\iteminfo_sak.lub` 已寫入名稱／說明／禮物箱圖示（借 644／665／666 資源）
- 已發布 patch／webdata（桌面 version 59／webdata 49 起含此六卡說明）


## 八、修改記錄

| 日期 | 修改 | 說明 |
|------|------|------|
| 2026-11-16 | 替代 | 推文 VIP 經驗道具 | 39011／39081／憑證店／寶石店改時效 VIP／星芒；見 `VIP經驗替代補償.md` |
| 2026-10-23 | 修復 | 限時 VIP4/5 無法接取 VIP 每日任務 | 每日任務改依終生等級（`vip_base_level`）判斷接取門檻與升級；升級改呼叫 `set_vip_lifetime`，避免覆蓋限時特權或清空到期時間。`vip_autofarm.txt` 新增 `get_vip_base_level`，`vip_daily_quest.txt` 修正入口/打怪/繳交/推文箱 |
| 2026-12-13 | VIP 機甲匠免消耗魔導戰甲燃料 | `skill.cpp` `skill_get_requirement()` 在 `no_mado_fuel` 判斷後加 `pc_ismadogear(sd) && pc_is_vip(sd)` 時歸零 `Magic_Gear_Fuel` 需求（`Pandas_AutoFarming_System` 區塊）。**待主人說「編譯」** |
| 2026-11-21 | 微風恐懼 VIP 免耗連射箭 | `battle.cpp` SC_FEARBREEZE val4 段加 `pc_is_vip`；對齊 `battle_consume_ammo`。**待主人說「編譯」** |
| 2026-10-11 | 個人倉庫 Stor3 需 VIP3 | `個人倉庫.txt`：Stor1／Stor2 免費、Stor3 需 VIP3+（`get_vip_level`，租用 VIP 也算）；VIP 到期 **不刪** stor3 物品（查過無任何到期清理腳本／DB event 動到 stor 表），再達 VIP3 即可取回。隨身管家遠程倉庫本來就 VIP3+。測服 only |
| 2026-09-24 | 調整 | 限時 VIP 卡商城價不受×2 | 全品×2 後誤變 300/560/1000、1000/1960/2900 → 改回 **150/280/500、500/980/1450**；轉蛋 15P／點數券／其餘維持×2。測服＋開服 `item_cash.yml` MD5 一致；請雙端 `@reloaditemdb` 後重登看商城 |
| 2026-09-23 | 優化 | 飛翅最短 3 秒／緊急逃跑(VIP3+)／死亡關掛 | 無怪傳送下限 5→3；緊急逃跑 **僅 VIP3+**（HP 低於 X%／被 X 隻圍攻，預設 20／3，0=關）＋共用 3 秒 CD；死亡立刻停內掛。`pc.cpp`／`pc.hpp`／`vip_autofarm.txt`／msg 3177。**測服 only；需編譯 map**＋`@reloadscript`；未部署開服 |
| 2026-09-22 | 調整 | 自動補品／新增自動輔助道具 | 補品僅 HP/SP；料理／覺醒／集中改「自動輔助道具」（最多 5 槽，buff 消失再喝）。`vip_autofarm.txt`＋`pc.cpp`／`pc.hpp`。**測服 only；需編譯 map**；未部署開服 |
| 2026-09-18 | 調整 | VIP3～5 常駐／掛機加成重分 | 常駐：V3 負重+1000／MHP+10%／Buff免費；V4 再＋Aspd+1；V5 再＋ALL+1／不耗箭矢子彈。掛機額外：詠唱 V3−30%／V4−40%／V5−50%；近戰遠程 Aspd V3+1／V4+2+Atk50／V5+3+Atk100；V4 天賜加速、V5 再＋聖母天擊。移除 V5 掛機移速+50%。`pc.cpp`／`battle.cpp`；需編譯 map |
| 2026-09-10 | 上架 | 限時 VIP 卡進現金商城 | Hot＋New；V4 150/280/500、V5 500/980/1450 P；測服＋開服 `item_cash.yml`；`@reloaditemdb` |
| 2026-09-10 | 修復 | VIP 掛機傭兵重登殘留 | 登入清 VIP 五種傭兵 class（腳本）；根因＝官方契約存檔。需 `@reloadscript`。完整根治待 src 編譯 |
| 2026-09-08 | 新增 | 限時 VIP 卡 39092～39097 | DB 加 `vip_base_level`／`vip_expire`（共用 MySQL）；測服腳本＋item_db＋本機 iteminfo；開服腳本未同步；未編譯；未發布客戶端 |
| 2026-09-04 | 無怪自動傳送開放 VIP1（落地） | 腳本／`pc.cpp` 門檻 `vip>=2`→`vip>=1`；登入不再對 VIP1 強制關；選單改「全 VIP」。VIP3 逃離門檻未動。需編譯 map |
| 2026-09-10 | VIP3/4/5 魔物過濾修復 | 名稱改存 ID；C++ 名稱解析強化；逃離／只打／不打同源修復；已編譯部署開服 |
| 2026-09-25 | VIP5 捨取入倉庫 | 僅「通過自動拾取掉率／類型／道具篩選」的撿取改入個人倉庫（管家開關，預設關）；**需編譯 map** |
| 2026-09-04 | VIP3/4/5 掛機魔物過濾 | VIP3+ 遇指定怪蒼蠅翅膀逃離；VIP4+ 只打白名單；VIP5 不打黑名單。腳本選單已同步開服；**需編譯 map** 後生效 |
| 2026-09-04 | 無限翅膀免費 | 39004／39005 改全員免費不扣 Zeny（藥水 39001~39003 仍 VIP 分級扣費） |
| 2026-09-05 | VIP 每日任務 | **修復完成不加 VIP 經驗**：`L_CompleteQuest` 自行重讀＋`vip_exp`/`progress` 原子寫入；打怪 onkill 同句寫入並改用 map 日期比對；繳交不再先標 progress |
| 2026-09-05 | VIP 每日任務 | **每日池徹底無 Boss／MVP**：打怪移除鐵劍(1203 Class:Boss)→死靈惡鬼(1291)；蒐集移除英雄證(968)／虎紋(1029)／虎皮(1030)（僅獸人英雄等 MVP）→透明布／恐怖的嘴／燈籠。主人回報「獸人英雄」來自蒐集英雄證 |
| 2026-09-05 | VIP 每日任務 | 改為每日完成／領獎最多 3 次（全免費）；移除 10 萬 Zeny 重置；`#vip_dq_done` 計次；滿 3 次不可再接／重抽；重抽仍清 `daily_quest_date` |
| 2026-09-04 | VIP 每日任務 | 修復重置：清 `daily_quest_date`＋可立刻接取；避免重置後無法再接、連扣 30 萬 |
| 2026-09-03 | VIP 每日任務 | 81+ 打怪池移除 MVP 法老王(1157)，改阿努比斯(1098)；任務類型仍僅打怪／蒐集 |
| 2026-09-02 | VIP 每日任務 | 移除血腥騎士池；可花 10 萬 Zeny 重置（每日 3 次）；NPC 座標更正 148,161 |
| 2026-09-09 | VIP 等級即時生效 | 新增 `refresh_pandas_vip`；限時卡／GM／到期降級／禮包／任務升級無需重登；常駐加成靠清 `cached_vip_level` + `status_calc_pc`（掛機額外詠唱／Aspd・Atk 需掛機中重算） |
| 2026-08-21 | VIP4/5 自動狀態改掛機限定 | 僅 `pc_autofarm_start` 給予；`pc_autofarm_stop` 強制 sc_end；登入不再施放；腳本 timer 僅 `autofarm_active` 時刷新 |
| 2026-08-10 | 無怪自動傳送開放 VIP1 | 原本限制 VIP2+，改為 VIP1+ 也可使用 |
| 2026-08-10 | VIP 倍率調整 | VIP3=90%, VIP4=100%, VIP5=120%；新增道具掉落率也受 VIP 倍率影響；範圍從 0~100 改為 0~200 |
| 2026-08-10 | VIP3+ 輔助 NPC buff 免費 | 輔助人員的天使之障壁/聖母之祈福/天使之擊/全部施放，VIP3 以上免收費 |
| 2026-08-10 | VIP 經驗值系統 | 新增每日任務（擊殺100怪→10點VIP經驗）、論壇推文獎勵箱(39011, 50點)、自動升級機制（VIP1→2需300點，VIP2→3需1500點，VIP3為任務上限） |
| 2026-08-27 | 39011 加 Zeny | 論壇推文獎勵箱使用後另給 **1,000,000 Zeny**；函式改為 `getarg(道具,經驗,Zeny)` |
| 2026-08-11 | 每日任務改版 | 改為隨機兩種：打指定怪物50隻（依等級分5段）或蒐集指定道具10個（依等級分5段）；打怪自動計數，蒐集回NPC繳交；SQL 新增 quest_type/quest_target/quest_required/quest_progress 欄位 |
| 2026-08-11 | 修復 | callsub 變數作用域問題改為內聯代碼；getitemname null 檢查；道具ID修正 |
| 2026-08-11 | 無限道具 VIP 費用 | 39001~39005 加入 VIP 分級扣 Zeny（VIP1=100%、VIP2=50%、VIP3+=免費）；藥水改為 Delayconsume 真正無限；客戶端說明更新 |
