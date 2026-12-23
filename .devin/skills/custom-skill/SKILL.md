---
name: custom-skill
description: >-
  本服自創技能（FR_*）：skill.hpp 枚舉 ID、skill_db.yml、battle／skill／status.cpp、
  SC／EFST、constants、NoSave／toggle／timer、狀態列、學習書 SKILL_PERM_GRANT、
  客戶端 SkillID／SkillInfoList／SkillDescript／SkillTreeView（CP950）、三套技能圖、stateicon tga、特效。
  Use when adding custom skills, FR_*, 自創技能, 新增技能, SkillInfoList, SkillTreeView, skillicon,
  stateicon, EFST_FR_, SKILL_PERM_GRANT, 學習書, FR_IMPACT_STUN, FR_MASS_RECOVERY,
  FR_TRIPLE_ARROW, FR_BURNING_SPIRIT, FR_BROTHERHOOD_CALL, FR_THUNDER_CLOUD_STORM,
  FR_GLASS_CANNON, or skill "NAME",lv.
---

# 新增／修改自創技能

**必讀手冊（給人／細節）**：根目錄 `自創技能.md`  
**技能編號／放技方式（常加新技）**：`自創技能.md` **§〇之一**（路徑 A「其他」vs 路徑 B 職業樹＋Job 點）  
**編碼**：改客戶端 lub／iteminfo → 先讀 skill `client-encoding`  
**狀態列短 rule**：`.cursor/rules/custom-skill-status-icon.mdc`  
**規則摘要**：`規則.md` §15

**禁止**：改官方技能數值假裝新技；未下令編譯／部署開服／發布 patch。  
**預設只改測服**：`Pandas-1.2.4`＋本機 `自由仙境`。  
**新 `FR_*` 預設走路徑 A（其他分頁）**；要掛職業樹用 Job 點才走路徑 B（見 §〇之一）。

---

## 技能／狀態圖必須獨立繪製（主人定案・必守）

**以後自創技能都要繪製圖片**；需要上狀態的也要有**狀態圖片**。

| 做 | **禁止** |
|----|----------|
| 每一招自己的**設計風格**（技能圖＋狀態圖皆然） | **沿用同一張圖**一直用、多招交差共用同一張臨時 bmp／tga |
| 正式／給玩家前：獨立繪製三套 UI `item\FR_*.bmp`（＋建議 skillicon） | 複製上一招／兄弟技圖檔改檔名交差糊弄 |
| 有 SC／時效：獨立 `effect\FR_*.tga`＋stateicon（風格可辨識、不與其他 `FR_*` 共用） | 多招共用同一張 stateicon／effect tga |

- **可暫借官方圖**：僅限**原型驗證**（本機測行為／封包／狀態列邏輯）。  
- **正式／給玩家前必須獨立繪製**——發布 patch／webdata 前不得仍是借用圖或與其他 `FR_*` 同圖。  
- 說明：三套 UI 技能圖＋stateicon／effect tga；風格需可辨識。詳見 `自創技能.md` §3.4／§3.5；狀態列短 rule：`custom-skill-status-icon.mdc`。

---

## 自創技走「其他」分頁（慣例・必守）

本服 `FR_*`／學習書／combo 授予技，技能窗顯示在左側「**其他**」分頁——**不是**初學者／1 轉／2 轉職業格。

| 做 | 不做 |
|----|------|
| 學習書：`skill_db` `Flags.IsQuest: true`（對齊 `ALL_INCCARRY`） | **禁止**把 `FR_*` 塞進 `SkillTreeView` 的 `JT_*` 職業格 |
| 客戶端：`SkillID`＋`SkillInfoList`＋`SkillDescript`＋三套技能圖 | **禁止**為「讓玩家看得見」去改職業樹空格 |
| `SkillInfoList` **對齊裝備給技**（`FR_IMPACT_STUN`／`ALL_INCCARRY`：**不要** `Type = "Quest"`） | **禁止**抄 `NV_FIRSTAID` 的 `Type = "Quest"`（急救在職業樹格內；「其他」技不加） |

**客戶端行為**：已學會、且不在任一職業樹格子 → **自動進「其他」**（裝備臨時技與書永久技同一條路）。  
正確：客戶端 SkillID／InfoList／Descript／圖；學習書另加服務端 `IsQuest`；**不必、也不該**動 `SkillTreeView`。

### 裝備給技 vs 學習書（對照・顯示同源）

| | 裝備／卡片 combo | 學習書永久 |
|--|------------------|------------|
| script | `skill "FR_*",lv;`（預設 TEMP） | `skill "FR_*",1,SKILL_PERM_GRANT;` |
| 記憶體 flag | `SKILL_FLAG_TEMPORARY` | `SKILL_FLAG_PERM_GRANTED`（DB `flag=3`） |
| 何時出現在「其他」 | 穿上 → `pc_skill` → **`clif_addskill`（0x111）** | 學會當下有 ADD_SKILL；**重登**若只靠 `skillinfoblock`（0x10f）此客戶端可能不進「其他」 |
| 服務端補丁 | — | `clif_skillinfoblock` 結尾對 `PERM_GRANTED` **再送一次** `clif_addskill`（2025-07-16） |
| `skill_db` IsQuest | 通常**不必** | **要** |
| SkillInfoList | 無 `Type`（範例 9500～9504） | **同樣無 `Type`** |

### ★ 書技重登「其他」不顯示（主人確認・正確修法・必守）

**症狀**：`skill` 表已有（例 9505 `flag=3`），穿裝備給技看得到「其他」，書永久技重登 Alt+S「其他」空。

| | 說明 |
|--|------|
| **根因** | `SKILL_PERM_GRANT` 進 DB OK；重登若**只**送 `clif_skillinfoblock`（**0x10f**）、**不**送 `clif_addskill`（**0x111**），此 2025-07-16 客戶端「其他」分頁不顯示。裝備給技穿上走 `pc_skill`→`clif_addskill`，所以看得見。 |
| **正確修法** | `src/map/clif.cpp`：`clif_skillinfoblock` **結尾**對 `SKILL_FLAG_PERM_GRANTED` **再呼叫** `clif_addskill`（已落地；勿刪）。 |
| **禁止** | **禁止**用 NPC／腳本「刷新技能」權宜（例已刪的 `fr_skill_refresh`）。根因在封包，權宜會再發。 |
| **客戶端一併** | IsQuest；**勿**掛 `JT_*`；SkillInfoList **勿**亂加 `Type=Quest`（急救才用）；對齊裝備給技 InfoList。 |

另：**開服**若未部署該技 `skill_db`，`pc_validate_skill` 會清掉記憶體——測書技請連測服 **6901**。

### 血淚（2026-09-24）

1. **誤掛 `JT_MAGICIAN`**：高巫／巫師 2 轉頁空白或搞亂官方樹；還原後自創改走「其他」才正常。  
2. **`SkillTreeView` 中文必須 CP950／Big5**（Latin1 1:1）；UTF-8 會變「穠機職？」亂碼。壞了自 `D:\rogrf` **整檔還原**。  
3. **誤加 `Type = "Quest"`**：以為能讓書技進「其他」；實際能顯示的是裝備給技／`ALL_INCCARRY` 那種**無 Type** 寫法。9505／9506 已改回對齊 `FR_IMPACT_STUN`。  
4. **DB 有／Alt+S 無**：只送 0x10f；修 `clif_skillinfoblock` 補 `clif_addskill`（上表）。主人已確認雷雲風暴進「其他」。  
5. 詳見 `自創技能.md` §3.0。

---

## 下一個 agent 從哪讀起

1. `自創技能.md` **§〇之一**（編號＋路徑 A／B 決策）→ 再讀本檔檢查清單  
2. 本檔「其他」分頁慣例（路徑 A）＋檢查清單 → 勾完再動手  
3. `自創技能.md` §〇 ID 占用、§3.0、流程；路徑 B 另見 §〇之一 D（神射手狼技）  
4. 對齊實例：`FR_THUNDER_CLOUD_STORM`（9505／書39189／EFST1451）或 `FR_GLASS_CANNON`（9506／書39190／EFST1452）

---

## ID 占用（新增前先對）

| 類型 | 已用 | **下一個建議** | 禁區 |
|------|------|----------------|------|
| 技能 ID（`e_skill`） | **9500～9571**（9566～9568＝隨機附魔自動施放專用；9569＝召喚術；9570＝雙重破壞；9571＝重斧擊） | **9572** | **10000～10099**（客戶端當公會技→快捷鍵拖不動） |
| EFST（狀態列 Icon） | **1450～1466**（1463／1464＝變身卷軸；1465／1466＝殺戮模式／防護） | **1467** | 勿佔 `EFST_EDP`／`EFST_DARKCROW` 等官方 |
| SC | `SC_FR_BURNING_SPIRIT`／`THUNDER_CLOUD_STORM`／`GLASS_CANNON`／`SWORD_WAVE`／`RENEW`／`ARCANE_BARRIER`／`HUNTERS_MARK`／`BATTLE_VOICE`／`GUARDIAN_SPIRIT`／`TEMPERED_SOUL`／`HOMUN_RESONANCE`／`SMOKE_BOMB`／`LUNAR_STANCE` | 新 `SC_FR_*` 加在 `SC_MAX` 前 | — |
| 學習書道具 | **39189～39249**（39189／39190／39191＝舊三招；39192～39202＝通用被動 11 本；39203～39249＝職業自創 47 本） | 見 `自創.md` 閒置 ID | — |

> 生效檔以 **`db/import/skill_db.yml`（＋`import-tmpl`）與 `src/map/skill.hpp`** 為準；本表僅供快速對號，新增後請回寫 `自創技能.md` §〇。

命名：`FR_`＋大寫底線；enum／yml `Id`＋`Name`／客戶端 `SkillID` **三端同一數字與字串**。

---

## 總流程（建議順序）

```
1. 定案：ID、FR_*、行為、給技方式（combo／書）、特效、有無 SC／時效／toggle、圖風格
2. 服務端 enum → skill_db 雙寫 → battle／skill／status（＋SC／EFST／constants）
3. 給技：combo `skill "FR_*",lv;` 或書 `SKILL_PERM_GRANT`＋iteminfo＋自創.md
4. 客戶端：SkillID → SkillInfoList（前筆 },）→ SkillDescript（＋.lua）
5. 圖：本招獨立繪製三套 UI `item\FR_*.bmp`（必要）；建議 skillicon；
   有 SC → 本招獨立 stateicon＋effect\*.tga（禁與其他 FR_* 共用臨時圖）
6. 編譯／reload（見下）→ 本機測 → 正式前換獨立繪圖 → 主人下令才雙端發布
7. record.md；自創.md；套裝相關 → 套裝.md
```

---

## 檢查清單（複製勾選）

### A. 服務端

```
- [ ] skill.hpp：e_skill 新 FR_* = ID（下一個 9566；避開 10000～10099）
- [ ] db/import/skill_db.yml ＋ import-tmpl 雙寫（Id／Name／Type／Target／Sp／CD／Duration／Status／Flags）
- [ ] 有 SC：status.hpp 加 SC_FR_*（SC_MAX 前）
- [ ] 有狀態列：status.hpp 加 EFST_FR_* = 下一個閒置號（EFST_MAX 前；現下一個 1465）
- [ ] script_constants.hpp：export_constant(SC_*)＋export_constant(EFST_*)
- [ ] status.yml 雙寫：Icon: EFST_FR_*；DurationLookup: FR_*；Flags.NoSave（下線結束則 true）
- [ ] skill.cpp：castend（傷害／nodamage／toggle／sc_start）
- [ ] battle.cpp：倍率／最後結算加成（例玻璃大砲×1.5）
- [ ] status.cpp：timer／週期效果／扣 SP／自動結束條件（有週期必做）
- [ ] Toggle：skill_db Flags.Toggleable；castend 有 SC→status_change_end
- [ ] 無固定時限：sc_start 用 INFINITE_TICK；stateicon haveTimeLimit=0（仍要圖）
- [ ] 有固定時限：Duration1＝毫秒；stateicon haveTimeLimit=1＋%s＋COLOR_TIME
```

### B. 狀態列（有時效或 SC → **必做**）

```
- [ ] 獨立 EFST（禁止借 EDP／DARKCROW 改文案／圖）
- [ ] status.yml Icon＋DurationLookup
- [ ] 本機 stateicon：efstids.lub／stateiconimginfo.lub／stateiconinfo.lub
- [ ] texture\effect\FR_*.tga（檔名＝imginfo；**本招獨立繪製**，禁與其他 FR_* 共 tga）
- [ ] 有倒數：descript 含 { "%s", COLOR_TIME }；無時限（toggle）：haveTimeLimit=0 仍顯示名稱／說明
- [ ] 禁止：只有背後 timer、狀態欄空白；禁止多招共用同一張臨時／借用狀態圖（正式前須自繪）
```

詳見 `自創技能.md` §3.5。

### C. 給技／學習書

```
- [ ] 裝備 combo：item_combos.yml `skill "FR_*",lv;`（脫下靠 status_calc 清臨時技）
- [ ] 或永久學會：item_db 雙寫 Usable＋`skill "FR_*",1,SKILL_PERM_GRANT;`（已學會可退還書）
- [ ] 學習書／授予技：`skill_db` `Flags.IsQuest: true`；客戶端 **禁止**掛 `JT_*`；SkillInfoList **對齊裝備給技（勿 Type=Quest）** → 已學自動進「**其他**」
- [ ] **書技重登「其他」**：確認 `clif.cpp` `clif_skillinfoblock` 結尾對 `SKILL_FLAG_PERM_GRANTED` 有再送 `clif_addskill`（0x111）；**禁止** NPC 刷新權宜
- [ ] **勿改** SkillTreeView 職業格；若誤改／亂碼 → 自 `D:\rogrf` 整檔還原（編碼須 CP950，見下）
- [ ] Jobs：魔法書常用 Mage／Wizard／Sage； BardDancer（禁止單獨 Bard／Dancer）
- [ ] iteminfo_sak.lub（Latin1）＋自創.md 清單＋變更紀錄
```

### D. 客戶端（本機 `自由仙境`）

```
- [ ] SkillID.lub＋skillid.lua：FR_* = ID
- [ ] SkillInfoList.lub：前一筆結尾必須 }, ；第一字串＝圖名 FR_*；**結構對齊 FR_IMPACT_STUN（勿 Type=Quest）**
- [ ] SkillDescript.lub＋skilldescript.lua
- [ ] **禁止**往 JT_*（例 JT_MAGICIAN）職業樹掛 FR_*／授予技（見文首「其他」分頁）
- [ ] 三套 UI：texture\<韓文|Win950|Latin-1>\item\FR_*.bmp（缺 item\ → Resource File Loading fail）
- [ ] **本招獨立繪製**技能圖（風格可辨識）；**禁止**與其他 FR_* 共用同一張臨時／借用圖交差
- [ ] 建議：同路徑 skillicon\＋UI 根複本（同招同風格，非抄別招）
- [ ] 有 SC：stateicon 三檔＋**本招獨立** effect\*.tga（見 B；禁多招共 tga）
- [ ] 原型可暫借官方圖；**正式／發布前**必須換成獨立繪製
- [ ] 編碼：PowerShell ISO-8859-1（Latin1）1:1；禁止 UTF-8／Python big5 整檔覆寫
- [ ] 重開 freero：自創技在「其他」；各轉官方技正常；分頁中文非「穠機職？」
```

路徑：`自由仙境\data\luafiles514\lua files\skillinfoz\`、`...\stateicon\`。

#### SkillTreeView（血淚・必守）

- **本服慣例**：自創／授予技走「**其他**」——**不要**改 `SkillTreeView` 的 `JT_*` 職業格  
- 若誤改導致亂碼／空白：自 `D:\rogrf\data\luafiles514\lua files\skillinfoz\SkillTreeView.lub`（及 `.lua`）**整檔還原**  
- 檔內「初學者」「1轉職業」等分頁標籤＝**CP950／Big5** bytes（與 `iteminfo_sak.lub`／`titletable.lub` 同思路）  
- **正確**：Latin1（ISO-8859-1）1:1 讀寫；要插中文用 `GetEncoding(950).GetBytes` 再塞進 Latin1 字串  
- **禁止**：UTF-8 編輯器直接存、`Set-Content -Encoding utf8`、把 Unicode 字串當 UTF-8 寫入  
- **徵兆**：分頁「穠機職？」亂碼；或 1／2 轉頁空白（曾塞 `JT_MAGICIAN`）  

### E. 編譯／測服／發布

```
- [ ] 僅 yml：@reloadskilldb／@reloaditemdb／@reloadstatusdb（Icon 已在 binary）
- [ ] 改 src／新 EFST／新 SC：說明後等主人同意 → `.\安全編譯.ps1`（Win32 整包、`/m:2`＋`CL_MPCount=1`＋低優先權；禁止直接呼叫 MSBuild）→ 提醒主人重開 map
- [ ] 客戶端 lub／圖：重開 freero（不必編譯）
- [ ] 測服＝Pandas；開服＝須主人下令部署；禁止自動開服
- [ ] 測 OK＋主人下令「發布」→ 桌面 patch＋webdata 都要（技能 lub／圖／iteminfo）
- [ ] record.md；自創.md；必要時套裝.md
```

---

## 路徑速查

| 端 | 檔案 |
|----|------|
| enum | `src/map/skill.hpp` |
| SC／EFST | `src/map/status.hpp`、`script_constants.hpp` |
| DB | `db/import/`＋`import-tmpl/`：`skill_db.yml`、`status.yml`、`item_db.yml`、`item_combos.yml` |
| 行為 | `src/map/skill.cpp`、`battle.cpp`、`status.cpp` |
| 客戶端技 | `自由仙境\data\luafiles514\lua files\skillinfoz\` |
| 狀態列 | `...\stateicon\`＋`data\texture\effect\*.tga` |
| 技能圖 | `data\texture\<三套UI>\item\FR_*.bmp` |

---

## 給技兩模式

| 模式 | 寫法 | 失去條件 |
|------|------|----------|
| 裝備／套裝 | `skill "FR_*",lv;`（combo 或 Script） | 脫下／條件不足 → 臨時技清除 |
| 學習書永久 | `skill "FR_*",1,SKILL_PERM_GRANT;` | 永久（`skill` 表 flag=3）；**另需** `IsQuest: true`；客戶端 InfoList **同裝備給技（勿 Type=Quest）**；登入後須靠 `clif_addskill` 才穩進「其他」（見 `clif_skillinfoblock` 補送） |

學習書骨架見 `自創技能.md` §2.6；實例 39189／39190。

---

## SC／timer／toggle 速查

| 模式 | skill_db | src 要點 | 狀態列 |
|------|----------|----------|--------|
| 固定時效 buff | `Duration1`＋`Status:` | `sc_start(..., skill_get_time(...))`；`NoSave` | `haveTimeLimit=1`＋`%s` |
| 週期 tick | `Duration1`＝間隔或總長 | `status.cpp` case SC：timer 固定 ms／扣 SP／結束 | 同上 |
| Toggle 無時限 | `Flags.Toggleable`；`Duration1`＝tick 間隔 | 有 SC→end；否則 `sc_start`＋`INFINITE_TICK` | `haveTimeLimit=0`（仍要圖＋名稱） |

實例：雷雲＝固定 60s＋每秒落雷；玻璃大砲＝toggle＋每秒扣 SP＋魔法×1.5。

---

## 特效顯示（頭上名稱）

- 要自創名 → `clif_skill_damage`／`nodamage` **送本技 ID**（勿送 `SM_BASH`／`AC_DOUBLE`）
- 可 remap 官方 ID 借特效，但頭上名稱會變官方名
- 週期落雷等可用 `clif_specialeffect(EF_THUNDERSTORM)` 等 effect ID

---

## 現有自創技（9500～9565，共 66 招）

### 9500～9507（舊制）

| ID | 名稱 | 給技 | 狀態／EFST |
|----|------|------|------------|
| 9500 | 衝擊之暈 | 嗜血 combo | 瞬發；ATK 250%；**30% 機率暈眩**（0.5～7 秒，70% 落 <4 秒／30% 落 ≥4 秒，無視 VIT）；顯示送本技 |
| 9501 | 群體回復術 | 巫毒 combo | 顯示 `AL_RUWACH` |
| 9502 | 三重矢 | 游隼 combo | **每段 220% ATK × 3 段＝合計 660%**（2026-10-01 主人指定；原為二連矢 Lv10 單段 190%）；顯示送本技 |
| 9503 | 燃燒鬥志 | 鬥志 combo | SC；EFST **1450**；300s |
| 9504 | 兄弟來了 | 兄弟會 combo＋AutoSpell | mob 31021 |
| 9505 | 雷雲風暴 | 書 **39189** | SC；EFST **1451**；60s |
| 9506 | 玻璃大砲 | 書 **39190** | SC；EFST **1452**；toggle |
| 9507 | 劍氣波 | 書 **39191** | SC；EFST **1453**；toggle |

### 9508～9518（全職業通用被動 11 招，書 39192～39202）

負重增加／敏捷提升／力量提升／智慧提升／幸運之星／命中提升／鋼鐵防護／生命提升／高級生命提升／魔力提升／高級魔力提升。
純被動：無 SC、無狀態列、加成集中在 `status.cpp`（見 `自創技能.md` §二之七）。

### 9519～9565（職業自創 47 招，書 39203～39249）

25 個職業「一轉 2 招（全線共用）＋二轉各 2 招」。製作區：`client_patch/47_custom_skills/`（批次 1～4 片段＋`drop_sprites/`）。
現況（2026-10-11 盤點）：已編譯、正式服 `skill_db`／`map-server.exe` 與測服一致、客戶端已發布（細節以 `record.md` 為準）。**之後的改動**仍一律先落測服，等主人同意才編譯、下令才部署／發布。

細節與特效定案：`自創技能.md` §七；完整企劃：`職業自創技能企劃.md`。

---

## 常見坑（一秒對照）

| 現象 | 原因 |
|------|------|
| `SKILL_INFO_LIST` nil | 前筆缺 `},` |
| `item\FR_*.bmp` fail | 圖沒進 **item\\** 或缺三套 UI |
| 快捷鍵拖不動 | ID 在 10000～10099 |
| 狀態欄空白／借官方名 | 漏獨立 EFST／stateicon；或佔用 EDP／DARKCROW |
| `@reloadstatusdb` Icon 空白 | 新 EFST **未編譯**進 map |
| `Invalid item job Bard` | 改 `BardDancer` |
| 頭上變「狂擊／二連矢」 | 顯示封包送了官方技 ID |
| 技能欄分頁「穠機職？」等亂碼 | `SkillTreeView` 中文被存成 **UTF-8**；應 **CP950**；可對照 `D:\rogrf` 好檔還原 |
| 1／2 轉頁空白／官方樹亂 | 誤把 FR_* 塞進 `JT_*`（例 `JT_MAGICIAN`）；還原 SkillTreeView；自創改走「其他」 |
| 書學會後「其他」怪圖／幾乎空 | DB 常已有 flag=3；InfoList 勿加 `Type=Quest`（應對齊裝備給技）；缺 SkillID／圖也会怪。**勿**掛職業樹 |
| 書學會後重登欄／快捷不見 | 先查 `IsQuest`＋SkillID／InfoList；若 DB 有仍空→缺 `clif_skillinfoblock`→`clif_addskill`（PERM_GRANTED）。**禁止** NPC 刷新；**勿**掛職業樹 |
| DB 有 flag=3、裝備技看得到、書技重登「其他」空 | 只送 0x10f；修 `clif.cpp` 補 0x111（見文首★）。勿再發明權宜 |
| 網頁舊說明／圖 | 只發桌面 patch，漏 webdata |
| 多招技能欄／狀態列長一樣 | **禁止**沿用同一張圖；每招自繪技能 bmp＋（有 SC）獨立 tga；正式前勿留借用圖 |
| 發布後玩家說「還是群體回復那張圖」 | 原型暫借未換成獨立繪製就發了；補繪後雙端再發 |

---

## 相關 skill／文件

- `自創技能.md` — 完整手冊  
- `client-encoding` — lub／iteminfo 安全改檔  
- `add-custom-item` — 學習書道具／iteminfo  
- `compile-and-deploy` — Win32 `/m:2`（須主人同意）  
- `自創.md`／`套裝.md`／`客戶端更新.md`
