# R 版套裝與客戶端核對清單（給 Cursor 後續施作交接用）

> **建立日期**：2026-12-04  
> **比對基準**：正式服 `C:\Users\adi\Desktop\開服\`（`db/re/`＋`db/pandas/re/`＋`db/import/`＋`npc/re/`）對照本機客戶端 `C:\Users\adi\Desktop\自由仙境\`（`System\iteminfo_sak.lub`、`DATA.INI` 全部 10 個 GRF、`data\` 散檔、`resnametable.txt`、`accessoryid.lub`／`accname.lub`）。  
> **本檔定位**：整理「已有的項目」與「缺少的項目」，供後續交給 Cursor 補圖、補 `iteminfo_sak.lub`、繁體化 NPC 與加傳送員入口。

---

## 給 Cursor 的必守規則提醒

1. **改 `iteminfo_sak.lub` 禁止用 UTF-8 或 Python Big5 寫入**：必須先備份，並用 PowerShell `ISO-8859-1`（Latin1）位元組模式 1:1 保留 EUC-KR 資源名；搜尋 `identifiedDescriptionName`／`identifiedResourceName` 時務必避免誤匹配 `unidentified*`。
2. **改 `npc/**/*.txt` 必須維持 Big5／CP950＋CRLF**：只能用位元組寫入，改完跑 `python tools\check_npc_encoding.py <檔>`；腳本繁體化僅翻譯對話與選項文字，禁止翻譯函數名、變數名、陣列名、標籤名與腳本指令。
3. **未經主人明確說「編譯」禁止自行編譯**；預設先改測試服 `Pandas-1.2.4`，部署正式服 `開服` 與發布雙端補丁須等主人明確下令。
4. **自創／補圖圖示**須寫入三套資料夾名（韓文、桌面 CP950、網頁 Latin-1），詳見 `新增道具.md`。

---

## 一、9 大 R 版套裝系統：已有 vs 缺少總表

> 以下 9 大系統的官方副本與製作／附魔 NPC **皆已載入於 `開服\npc\re\scripts_athena.conf`**（目前為官方英文原版對話）。

| 系統 | 客戶端地圖狀態（`.rsw/.gnd/.gat`） | 裝備／材料／附魔狀態（`iteminfo`＋`.bmp`＋`.spr`） | 缺少項目（待補） |
|---|---|---|---|
| **1. 時光套（古老古城＋蛇皮）** | ✅ **5/5 全齊**：`glast_01`, `1@gl_k`, `2@gl_k`, `dali`, `1@face` | ✅ **100% 全齊**（時光靴、改良時光靴、結晶/凝聚/污染魔力、6 大神附魔、蛇皮） | **無缺漏**（可直接開放） |
| **2. 戰死套（戰死者之墓 Bio5）** | ✅ **3/3 全齊**：`lighthalzen`, `lhz_dun_n`, `lhz_d_n2` | ✅ **183/183 全齊**（14 頂戰死頭 `18971`～`18984` 男女穿戴 `.spr` 全齊、戰死者斗篷、靈魂/碎片/精銳附魔全齊） | **無缺漏**（可直接開放） |
| **3. 莫拉職業套裝（霧林＋莫拉村）** | ✅ **4/4 全齊**：`mora`, `bif_fild01`, `bif_fild02`, `1@mist` | ✅ **100% 全齊**（莫拉幣、各三轉職業套裝、附魔） | **無缺漏**（可直接開放） |
| **4. 幽靈皇宮（薩諾斯武器／灰色裝）** | ✅ **2/2 全齊**：`dali02`, `1@spa` | ✅ **100% 全齊**（灰色碎片、薩諾斯全系列武器、灰色防具） | **無缺漏**（可直接開放） |
| **5. 恐怖玩具工廠（席琳套）** | ✅ **2/2 全齊**：`xmas`, `1@xm_d` | ✅ **100% 全齊**（血腥硬幣、席琳蝴蝶結 `18849` 男女 `.spr` 齊全、席琳胸針與材料） | **無缺漏**（可直接開放） |
| **6. 魔神殿＆查爾斯頓（EP14.3／15.1）** | ✅ **8/8 全齊**：`moro_cav`, `1@eom`, `1@dth1~3`, `1@rev`, `verus04`, `1@mcd` | ✅ **100% 全齊**（魔神精華、英雄徽章、查爾斯頓零件與強化裝） | **無缺漏**（可直接開放） |
| **7. 幻影迷宮系列（11 張圖）** | ✅ **11/11 全齊**：`pay_d03_i`, `gef_d01_i`, `ice_d03_i`, `tur_d03_i`, `tur_d04_i`, `ein_d02_i`, `com_d02_i`, `prt_mz03_i`, `iz_d04_i`, `iz_d05_i`, `ant_d02_i` | ✅ **265/265 全齊**（2026-12-04 已補 `29208`/`29210` iteminfo） | **無缺漏** |
| **8. EP17.1 幻想叢書（恩典／幻象／OS）** | ✅ **9/9 全齊**：`sp_cor`, `sp_os`, `sp_rudus`, `sp_rudus2`, `sp_rudus3`, `1@cor`, `1@os_a`, `1@os_b`, `1@rgsr` | ✅ **111/111 全齊**（2026-12-04 已補 `100903` iteminfo） | **無缺漏** |
| **9. EP17.2 賢者遺產（全自動 Automatic）** | ✅ **13/13 主圖與副本全齊**：`ba_in01`, `ba_maison`, `ba_pw01~03`, `ba_bath`, `ba_2whs01~02`, `ba_lost`, `1@ghg`, `1@bamn`, `1@lost`, `1@herbs`（註：`TwilightGarden` 另用 `1@bamq` 過場圖，開啟前需確認；`1@bamd` 客戶端缺但本服腳本未用） | ✅ **130/130 全齊**（2026-12-04 已補 `9123`/`10043`/`10044`/`100902` iteminfo） | **無缺漏** |

---

## 二、缺少項目完整待辦清單（給 Cursor 逐項修復）

### 優先級 P0：現行遊戲內 NPC／商城／`db/import` 會直接踩到的缺圖（共 6 筆）

> **2026-12-04 ~03:22 複驗**：6 筆 iteminfo **皆在**；ResourceName 對應 **item＋collection .bmp 均在 GRF**（`data.grf`／`tro.grf`／`freero_locale.grf`）。00:09 修補仍有效，**無需再補圖／再改 iteminfo**。

| ID | 類型 | DB 名稱 / AegisName | 缺少內容 | 實際引用位置 | 建議修法 |
|---:|---|---|---|---|---|
| **490087** | Armor | `Hourglass Necklace`（沙漏項鍊） | 缺 `iteminfo_sak.lub` 條目（玩家拿到會變未知蘋果） | `npc/custom/jobmaster.txt` L379（`getitem 490087,1;`） | 補 `iteminfo_sak.lub` 條目（含繁中名與說明），並確認對應圖檔存在 |
| **20603** | Armor | `Costume Ulysses Wings`（`C_P_Ulysses_Feather`，`View: 85`） | 缺 `iteminfo_sak.lub` 條目 | `db/import/item_db.yml` L11090 | 補 `iteminfo_sak.lub` 條目（並確認 `View: 85` 披肩 `.spr/.act` 是否齊全） |
| **39192** | Usable | `負重增加技能書`（`FR_Passive_Weight_Book`） | 缺 `iteminfo_sak.lub` 條目 | `db/import/item_db.yml` L20441（純自創） | 補 `iteminfo_sak.lub` 條目與可用圖示 |
| **5054** | Armor | `Assassin Mask`（刺客口罩） | 有 `iteminfo` 與大圖，**缺背包小圖 `item\어세신마스크.bmp`** | `npc/custom/itemmall.txt` L33（商店販售中） | 從大圖縮圖或補進 `item\어세신마스크.bmp`（三套資料夾名） |
| **39010** | Usable | `世界地圖移動卷`（`WorldMap_Move_Scroll`） | `identifiedResourceName = 이벤트_보상상자` 缺小圖與大圖 | `db/import/item_db.yml` L401（純自創） | 改指現有卷軸圖示或補對應 `.bmp` |
| **39998** | Card | `Rudo Card (stub)`（`Rudo_Card_J`） | `identifiedResourceName = 이벤트_보상상자` 缺小圖與大圖 | `db/import/item_db.yml` L26877（純自創 stub） | 改指卡片通用圖示 `이름없는카드` 或確認是否為測試殘留 |

### 優先級 P1：9 大 R 版套裝系統缺的 7 筆 `iteminfo_sak.lub`

> **2026-12-04 ~03:22 已完成（本機自由仙境，未發布）**：7 筆皆已補進 `System\iteminfo_sak.lub`（Latin1；`luac -p`＝0；MD5 `4FCA0834B0BEACB48B8A2A8A831EFDEC`）。圖皆**借用既有官方 ResourceName**（附魔石／蝴蝶翅膀／寵物蛋／耳環），未新畫自創圖。

| 所屬系統 | ID | 類型 | DB 名稱 / AegisName | 處理建議 |
|---|---:|---|---|---|
| 幻影迷宮 | **29208** | Card（附魔） | `SPabsorp2` / `SPdrain2_Top` | 補進 `iteminfo_sak.lub`（借用既有附魔石圖示） |
| 幻影迷宮 | **29210** | Card（附魔） | `HPabsorp2 3` / `HPdrain23` | 補進 `iteminfo_sak.lub`（借用既有附魔石圖示） |
| EP17.1 幻想叢書 | **100903** | Usable | `Border Area Cor Transport Wing` / `Teleport_Ep17_01` | 補進 `iteminfo_sak.lub`（借用蝴蝶翅膀圖示），或於 `Butterfly Merchant` 隱藏 |
| EP17.2 賢者遺產 | **9123** | Petegg | `Child Admin Beta Egg` / `Ep17_2_C_Admin1_Egg` | 補進 `iteminfo_sak.lub`（開放 EP17.2 寵物兌換時才需） |
| EP17.2 賢者遺產 | **10043** | PetArmor | `Little Headdress Beta` / `Ep_17_2_C_Admin1_Acc` | 同上 |
| EP17.2 賢者遺產 | **10044** | PetArmor | `Little Headdress Alpha` / `Ep_17_2_C_Admin2_Acc` | 同上 |
| EP17.2 賢者遺產 | **100902** | Usable | `Barmund Mansion Transport Wing` / `Teleport_Ep17_02` | 補進 `iteminfo_sak.lub`（借用蝴蝶翅膀圖示），或於 `Butterfly Merchant` 隱藏 |

### 優先級 P2：怪物掉落表（`mob_db`）有掉落但缺 `iteminfo_sak.lub`（共 7 筆，皆非裝備）

> **2026-12-04 ~03:22 複驗**：7 筆 iteminfo **皆在**（00:09 已補）；對應 `.bmp` 在 `tro.grf`，**無需再補**。

| ID | 類型 | DB 名稱 | AegisName | 掉落魔物範例 |
|---:|---|---|---|---|
| `6411` | Etc | Ripe Watermelon | `Ripe_Watermelon` | 成熟西瓜 |
| `6451` | Etc | Unknown Fish | `Unknown_Fish` | 活動波利 |
| `12608` | Usable | Splendid Box2 | `Splendid_Box2` | 金色甲蟲女王、2011 RWC Boss |
| `22652` | Usable | Brilliant Hat Box | `Brilliant_Hat_Box` | 風暴騎士、黑暗領主 |
| `22657` | Healing | Honey Songpyun | `Honey_Rice_Cake_` | 金色波利 |
| `25815` | Etc | Hardened Dust | `Ein_SOLIDDUST` | 劇毒、奪命毒霧 |
| `1000225` | Etc | Potato Chips | `GAMJammingChip` | 沉迷魔法薩納雷 |

### 優先級 P3：全 DB 其他有 `iteminfo` 但缺 `.bmp` 的官方舊道具（本服目前無商店／NPC 引用，視需要補）

- **裝備缺背包小圖 `item/*.bmp`（6 筆）**：`2361` 藍色奧黛（`파란아오자이`）、`2362` 紅色奧黛（`빨간아오자이`）、`2363` 白色奧黛（`하얀아오자이`）、`5301` Victory Hairband（`러시아리본`）、`5321` Bandana Merah Putih（`인도네시아헤어밴드`）、`19004` 幸福的氣球（`행복의풍선`）。
- **裝備缺說明大圖 `collection/*.bmp`（1 筆）**：`2240` 鬍鬚（Beard）。
- **非裝備缺小圖（14 筆）**：`7255`～`7261`、`7330`（Mystic Orb）、`7851`～`7853`（抽獎券）、`7968`（Weird Parchment3，資源名寫成 `(null)`）、`12701`（神秘箱子 `오래된_파란상자`）、`22825`（韓國服裝套裝1 `한국의상세트1`）。
- **其餘 DB 有裝備但無 `iteminfo`（4,811 筆）**：絕大多數是轉 R 版後 `db/re/item_db_equip.yml` 內建的未開放官方／四轉／jRO 裝備（`400000+`、`500000+`、`600000+` 等），`mob_db` 與 `item_cash_db` 皆無引用，**不需無故全補**，未來要開放哪一件再補哪一件即可。


### 傳送員 warper（測服 2026-12-04 ~03:25 完成）

- **已加（僅測服 `npc/custom/warper.txt`，MD5 `D948D5565599CFA46DDA1CA6C30F1446`）**：
  - `D8` 生體試驗：新增 `lhz_dun_n`（100,202）、`lhz_d_n2`（60,44）
  - `D52` 霸肋門德密穴：開頭新增 `ba_in01`（87,389，附魔／兌換 NPC 旁）
  - `naviregisterwarp`：戰死者之墓／安全區＋霸肋門德莊園內部（`ba_in01`）
- **未動開服**；測服生效請 `@reloadnpcfile npc/custom/warper.txt`（測服可用 `@reloadscript`；正式禁全域）
- 其餘捷徑現況：`glast_01`／`dali`／`sp_cor`／`ba_maison`／幻影密穴等多已有；Arena 另路翻 NPC 繁中
---

## 三、客戶端「有圖片、但 DB 無資料」項目整理（供主人評估）

客戶端 `iteminfo_sak.lub` 共有 **3,836 筆**（有名 3,789 筆＋無名佔位 47 筆）有實際 `.bmp` 圖檔，但伺服器 DB 內無資料：

### 1. 本服自創區 `39000–39999`（11 筆，須確認是漏建還是已廢棄）

| ID | 客戶端名稱 | 備註 |
|---:|---|---|
| `39622` | 史雷普尼爾胚料 | 神器胚料，客戶端有圖但 DB 無資料 |
| `39623` | 女神頸鍊胚料甲 | 同上 |
| `39624` | 女神頸鍊胚料乙 | 同上 |
| `39625` | 阿斯富力咖胚料 | 同上 |
| `39626` | 布林喜德胚料 | 同上 |
| `39627` | 海爾伯樂胚料 | 同上 |
| `39628` | 耶夢加得胚料 | 同上 |
| `39629` | 三十二朔月胚料甲 | 同上 |
| `39630` | 三十二朔月胚料乙 | 同上 |
| `39640` | 高密度鈣礦石箱子 | 礦石箱，客戶端有圖但 DB 無資料 |
| `39641` | 高密度鈽鐳礦石箱子 | 同上 |

### 2. 其他區段分布（共 3,778 筆有名道具）
- **`40000–49999`（816 筆）**、**`50000–99999`（1,588 筆）**：底層 `iteminfo_sak.lub` 沿用自舊私服整合包的殘留（如 `40001+` 攻擊符文、`46000+` 一星～十星武器［約 200 筆連 `freero_ext.grf` 都有圖］、`50000+` 大量自訂時裝）。
- **`10000–38999`（1,100 筆）**、**`100000+`（144 筆）**、**`0–9999`（130 筆）**：twRO／kRO 限定服飾、改良箱、轉蛋、頭飾與寵物蛋（如 `15382` (服飾)七夕喜鵲髮飾、`20736` 無敵斗篷、`400058` (服飾)跳動惡魔波利帽等），若未來要做新活動／轉蛋可直接拿來建進 `db/import/item_db.yml` 而免再找圖。

---

## 四、9 大 R 版套裝核心腳本、NPC 座標與製作規則速查

> 方便 Cursor 之後做**傳送員入口、繁體化、或前置任務簡化**時直接定位。

### 1. 時光套（古老古城時光靴 ＋ 巨神蟒蛇皮）
- **腳本位置**：
  - `npc/re/instances/OldGlastHeim.txt`（入口 `glast_01 204,273` `Hugin`，需求 Lv130+）
  - `npc/re/merchants/OldGlastHeim_merchants.txt`
  - `npc/re/instances/FacewormsNest.txt`（入口 `dali 72,55` `Interdimensional Device`，需求 Lv140+）
- **核心 NPC 與流程**：
  - `glast_01 210,273` `Hugin's Butler`：1 顆時間結晶（`6607`）換普通時光靴（`2499`）；穿著＋5 顆時間結晶升級成六屬性時光靴（`22000`～`22005`）或擴充職改良時光靴（`22107`～`22112`）。
  - `glast_01 212,273` `Hugin's Magician`（**無洞版附魔，不爆裝**）：用凝聚魔力（`6608`）升第 4 洞 Lv1→Lv4（`1/4/15/30` 顆，自選鬥志/名弓/魔力/體力/攻速/幸運），再花 `10` 顆抽第 3 洞神附魔（熊之力 `4875`／暴走魔力 `4876`／光速 `4877`／餓熊 `4878`／鷹眼 `4879`／幸運之日 `4880`）。
  - `glast_01 210,270` `Hugin's Craftsman`：5 顆時間結晶打洞（50% 成功，失敗爆裝；打洞後一般魔法師不收）。
  - `glast_01 184,283` `Dark magic master`（**打洞版 [1] 附魔，會爆裝**）：用凝聚魔力（`3/10/20/40/50`）＋污染魔力 `6755`（`1/2/4/7/10`）＋10 萬 Zeny，第 1 階 100%、第 2～5 階各 70%。
  - 蛇皮副本掉無洞（`20717`）／有洞（`20718`）巨神蟒蛇皮，搭時光靴觸發套裝效果。

### 2. 戰死套（戰死者之墓 Bio5 遠古頭飾 ＋ 戰死者斗篷）
- **腳本位置**：`npc/re/merchants/nightmare_biolab.txt`
- **入口與 NPC**：
  - `lighthalzen 321,218` `Ohno Tohiro`：交 10 張研究紀錄（`7347`）進 `lhz_dun_n`。
  - `lighthalzen 320,204` `A kid with black finger`：20 思念碎片（`22687`）＋15 萬 Zeny 進怪區；30 思念碎片＋200 萬 Zeny 進安全區 `lhz_d_n2`。
  - `lighthalzen 319,213` `Veteran Adventurer`：200/200/300 能量碎片（`6820`）換戰士的意志（`6469`）／嗜血（`6470`）／亡者寒氣（`6471`）。
  - `lighthalzen 312,296` `Bully`：能量微粒換能量碎片；50 能量碎片換思念碎片（`22687`）；666 能量碎片換被詛咒的碎片（`23016`）。
  - `lhz_dun_n 145,265` `Silent Mind`：3 個同類職業靈魂（`6814`～`6819`）換死者箱子（`22679`）開底材頭飾。
  - `Sorrowful Soul's Mind`（製作）：14 頂戰死頭（`18971`～`18984`）＝底材×1＋職業靈魂×1＋能量碎片×20（20%），或 **5 倍材料 100% 必成**；戰死者斗篷[1]（`20749`）＝無洞斗篷（`20748`）×1＋亡者寒氣×20＋能量碎片×100（20%），或 **5 倍 100% 必成**。
  - `lhz_dun_n 134,265` `Wandering Mind`（附魔）：用被詛咒的碎片（`23016`），第 4／3／2 洞各 10 顆，第 2 洞精銳附魔升級 Lv2（20 顆 80%）→Lv3（40 顆 70%）→Lv4（50 顆 50%）→Lv5（失敗洗掉附魔，不爆裝）。

### 3. 莫拉職業套裝（Lv100+ 三轉入門）
- **腳本位置**：`npc/re/instances/HazyForest.txt`、`npc/re/merchants/enchan_mora.txt`
- **NPC**：`mora 88~152` 一帶（`Artifact Crafter`、`Keeper of Secrets`、`Master Tailor` 等），用莫拉硬幣兌換各三轉職業 4 件套並附魔。

### 4. 幽靈皇宮（Lv120+ 薩諾斯吸血吸魔武器）
- **腳本位置**：`npc/re/instances/GhostPalace.txt`、`npc/re/merchants/ghost_palace_exchange.txt`
- **NPC**：`dali02 43,129` 進副本；`dali02 51,130` `Dimension Traveler` 用灰色碎片換全職業薩諾斯武器與灰色防具。

### 5. 恐怖玩具工廠（Lv140+ 席琳套）
- **腳本位置**：`npc/re/instances/HorrorToyFactory.txt`、`npc/re/merchants/HorrorToyFactory_merchants.txt`
- **NPC**：`xmas 237,303` 進副本；`xmas 240,291~297` 用血腥硬幣（`7642`）換華麗玫瑰（`18848`）→升級席琳蝴蝶結（`18849`），並合成席琳胸針（`2976+2977+2978+1000硬幣`）。

### 6. 魔神殿＆查爾斯頓（EP14.3／15.1）
- **腳本位置**：`npc/re/instances/TempleOfDemonGod.txt`、`npc/re/merchants/moro_cav_exchange.txt`、`npc/re/instances/CharlestonCrisis.txt`、`npc/re/merchants/enchan_verus.txt`
- **NPC**：`moro_cav 32~45`（魔神殿與魔神精華兌換附魔）、`verus04 63~165`（查爾斯頓與強化裝附魔）。

### 7. 幻影迷宮系列（Illusion Dungeons）
- **腳本位置**：`npc/re/merchants/enchan_illusion_dungeons.txt`、`npc/re/merchants/barters/enchan_illusion_dungeons.yml`
- **NPC**：各迷宮口兌換員（`pay_d03_i 160,45`、`gef_dun01 139,228`、`ice_dun02 153,18`、`alberta 226,28`、`com_d02_i 234,266`、`iz_d04_i 134,228`、`ant_d02_i 175,186`）＋附魔員 `prontera 90,115` `Illusion Enchanter`。

### 8. EP17.1 幻想叢書（恩典／幻象／OS）
- **腳本位置**：`npc/re/merchants/enchan_illusion_17_1.txt`、`npc/re/merchants/barters/quests_17_1.yml`、`npc/re/instances/CorOperation.txt`、`npc/re/instances/OsOccupation.txt`
- **NPC**：`sp_cor 106~152`（`Grace Operator`、`Elyumina`、`RS26`、`Rebellion`、`Butterfly Merchant`），用 `25723`／`25669`／`25668` 換恩典套、幻象防具、OS 武器與改造模組。

### 9. EP17.2 賢者遺產（全自動 Automatic）
- **腳本位置**：`npc/re/merchants/enchan_sage_legacy_17_2.txt`、`npc/re/merchants/barters/quests_17_2.yml`、`npc/re/instances/WaterGarden.txt`、`HiddenGarden.txt`、`LostFarm.txt`、`TwilightGarden.txt`
- **NPC**：`ba_in01 87,370~389`（`Lisa`、`Cube Lane`、`Spiera`、`Yeoncheong`、`Yecheon`），用霸肋門德餐券（`1000103`）把 +9 幻象防具升級全自動套裝並兌換高階模組。

---

## 五、建議交給 Cursor 的施作順序

1. **第一批（立即可補，影響現行玩家）**：修完「優先級 P0 的 6 筆缺圖／缺 `iteminfo`」（尤其是 `490087` 沙漏項鍊、`5054` 刺客口罩、`20603`、`39192`、`39010`、`39998`），以及「優先級 P1 的 7 筆 R 版缺漏條目」。
2. **第二批（開服主打 R 版套裝，玩家最有感）**：
   - 先把 **時光套（古城＋蛇皮）、戰死套（Bio5）、幽靈皇宮、恐怖玩具工廠（席琳套）** 加到傳送員（`warper.txt`）捷徑，並將這幾組官方英文 NPC 依規則繁體化。
   - 同步寫一份簡短玩家玩法指引或公告，讓玩家知道轉 R 後要去哪裡打時光靴與戰死頭。
3. **第三批（中期進度再決定）**：
   - 評估是否開放 **幻影迷宮／EP17.1（`sp_cor`）／EP17.2（`ba_in01`）**（如需免跑官方長主線，開傳送員直達並確認 `1@bamq` 地圖）。
   - 決定自創區 `39622–39641`（11 筆有圖無 DB 的神器胚料／礦石箱）要補建進 DB 或清理。
