# ROTP 文件站（本服筆記）

> 盤點日期：2026-12-08  
> 官網：https://llchrisll.github.io/ROTPDocs/  
> 專案：https://github.com/llchrisll/ROenglishRE  
> Cursor skill：`.cursor/skills/rotp-docs/SKILL.md`

## 網站是什麼

**RO Translation Project Documentation**（作者 **llchrisll**，延續 zackdreaver 的英翻）：kRO／跨服客戶端資源與翻譯的實務教學站。內容含安裝、WARP／NEMO diff、自訂道具／頭飾／披風、Multi-ItemInfo、Custom Lua Support（CLS）、以及 Discord 發佈的 `official_data.grf`／`kro_data.grf` 說明。

一句話：**英文翻譯專案＋大量客戶端客製指南**；本服主要拿它當「官方資源／外觀／Lua／GRF」參考，不是整包換成英翻客戶端。

## 目錄地圖（章節 → 一句話 → URL）

來源：站內 `sitemap.xml`（最後更新約 2026-12-02）。

### 首頁／FAQ

| 章節 | 一句話 | URL |
|------|--------|-----|
| 首頁 | 總覽＋YouTube 教學入口 | https://llchrisll.github.io/ROTPDocs/ |
| FAQ | 頭飾／披風看不到、缺圖、亂碼、exe 閃退等常見問答 | https://llchrisll.github.io/ROTPDocs/FAQ/ |

### Guides — 安裝／ItemInfo／Web

| 章節 | 一句話 | URL |
|------|--------|-----|
| Installation | 下載專案、ClientGenerator／Additions／CLS bat、data vs GRF、System 資料夾、WARP 系列、2025-07-16／2026 客戶端注意 | https://llchrisll.github.io/ROTPDocs/guides/install/ |
| Multi-ItemInfo | NeoMind 多檔 itemInfo：`ImportFiles`／`ImportTables`、`tbl_custom`／`tbl_override` | https://llchrisll.github.io/ROTPDocs/guides/multiitem/ |
| Web Service | Web 服務相關（本服較少用） | https://llchrisll.github.io/ROTPDocs/guides/webservice/ |

### Guides — Addons

| 章節 | 一句話 | URL |
|------|--------|-----|
| Custom Lua Support (CLS) | 自訂 Lua 拆到 `cls\`，WARP／NEMO 掛載；頭飾／robe／武器／隨機屬性等 | https://llchrisll.github.io/ROTPDocs/guides/addons/cls/ |
| jRO Enchants | jRO 附魔相關 addon | https://llchrisll.github.io/ROTPDocs/guides/addons/jro_enchants/ |
| Legacy | 舊版／相容說明 | https://llchrisll.github.io/ROTPDocs/guides/addons/legacy/ |
| StateIcon Patch | 狀態圖示補齊＋跆拳 Mild Wind 自訂 EFST | https://llchrisll.github.io/ROTPDocs/guides/addons/stateicon_patch/ |

### Guides — Client UI

| 章節 | 一句話 | URL |
|------|--------|-----|
| Enchant UI | 附魔介面 | https://llchrisll.github.io/ROTPDocs/guides/client/enchantui/ |
| Equipment Properties | 裝備屬性視窗 | https://llchrisll.github.io/ROTPDocs/guides/client/equip_prop/ |
| Rune Tablet | 符文板系統 | https://llchrisll.github.io/ROTPDocs/guides/client/runetablet/ |

### Guides — Customs（自訂內容）

| 章節 | 一句話 | URL |
|------|--------|-----|
| Basic Setup | 掉落 spr＋item／collection 圖＋itemInfo 基本欄位 | https://llchrisll.github.io/ROTPDocs/guides/customs/basic_custom/ |
| Headgears | `¾Ç¼¼»ç¸®` 男女 spr／act＋`accessoryid`／`accname`；Costume 改 Locations＋`costume=true` | https://llchrisll.github.io/ROTPDocs/guides/customs/headgears/ |
| Garments | 披風／翅膀：`·Îºê`＋`spriterobeid`／`spriterobename`／`transparentItem` | https://llchrisll.github.io/ROTPDocs/guides/customs/garments/ |
| Weapons | `weapontable` View／ClassNum、有無動畫武器 | https://llchrisll.github.io/ROTPDocs/guides/customs/weapons/ |
| Cards | 卡片客製 | https://llchrisll.github.io/ROTPDocs/guides/customs/cards/ |
| Hat Effects | `hateffectinfo`＋`texture\effect` | https://llchrisll.github.io/ROTPDocs/guides/customs/hateffects/ |
| Random Options | `enumvar`＋`addrandomoptionnametable` | https://llchrisll.github.io/ROTPDocs/guides/customs/random_options/ |
| Skill Icons | 技能圖：`skillid`／`skillinfolist`／`skilldescript`＋24×24 bmp | https://llchrisll.github.io/ROTPDocs/guides/customs/skill_icons/ |
| NPC／Mob／Pet | 怪物／NPC／寵物客戶端表 | https://llchrisll.github.io/ROTPDocs/guides/customs/npc_mob_pet/ |
| Navigation | 導航相關 | https://llchrisll.github.io/ROTPDocs/guides/customs/navigation/ |
| Disable Doram | 關閉朵拉族相關 | https://llchrisll.github.io/ROTPDocs/guides/customs/disable_doram/ |

### Misc

| 章節 | 一句話 | URL |
|------|--------|-----|
| **Custom Official GRFs** | **`official_data.grf`／`kro_data.grf` 說明（下載在 Discord）** | https://llchrisll.github.io/ROTPDocs/misc/custom_officials/ |
| Contribution | 貢獻翻譯；Notepad++ **ANSI**、關自動偵測編碼 | https://llchrisll.github.io/ROTPDocs/misc/contribution/ |
| Sprite Folder | EUC-KR／ANSI 精靈資料夾與職業路徑對照表 | https://llchrisll.github.io/ROTPDocs/misc/spritelist/ |
| Lua Dependencies | Lua 相依關係（acc／robe／skill／stateicon 等） | https://llchrisll.github.io/ROTPDocs/misc/lua_dependencies/ |
| Implementations | 各客戶端日期起支援的 UI／系統檔清單 | https://llchrisll.github.io/ROTPDocs/misc/implementations/ |
| Grade／Refine Prob (kRO) | 精煉／階級機率參考 | https://llchrisll.github.io/ROTPDocs/misc/grade_prob_kro/ 、…/refine_prob_kro/ |

## 对本服最實用的 Top 條目

對照工作流：`自由仙境`（PACKETVER **20250716**）、`客戶端更新.md`、`新增道具.md`、`client-encoding`／`costume-items`／`custom-skill` skills。

| 優先 | 章節 | 為何對本服有用 | 本服注意 |
|------|------|----------------|----------|
| 1 | [Custom Official GRFs](https://llchrisll.github.io/ROTPDocs/misc/custom_officials/) | 補 **kRO `data.grf` 沒有**、來自 jRO／iRO 等的 spr／texture；與本機 `official_data.grf` 同源概念 | 下載走作者 Discord；**不要**整包灌進 `htdocs\patch`；只抽缺的檔進 `自由仙境`／既有 GRF（如 `freero_ext`），再增量發布 |
| 2 | [FAQ](https://llchrisll.github.io/ROTPDocs/FAQ/) | 「披風看不到→看 spriterobe／ClassNum」「缺圖→official_data」與本服故障模式一致 | 本服編碼／發布規則優先於站上英翻建議 |
| 3 | [Garments](https://llchrisll.github.io/ROTPDocs/guides/customs/garments/) | 披風四環：`spriterobeid`／`name`／`transparentItem`／`·Îºê` | 對齊 `costume-items`；另守 **短版共用 spr 覆蓋 → 0xc0000005**（`client-robe-crash`） |
| 4 | [Headgears](https://llchrisll.github.io/ROTPDocs/guides/customs/headgears/) | AccName／AccessoryId／男女精靈路徑 | 網頁 AccName 用 windows-1252；本機服飾走 `服飾.md` |
| 5 | [Basic Setup](https://llchrisll.github.io/ROTPDocs/guides/customs/basic_custom/) | 掉落／背包／說明圖＋itemInfo 欄位（ClassNum／costume） | 本服 iteminfo 是 **`System\iteminfo_sak.lub`（Big5+EUC-KR）**，不是 `SystemEN\itemInfo.lua`；改檔走 `client-encoding` |
| 6 | [Installation](https://llchrisll.github.io/ROTPDocs/guides/install/) | DATA.INI GRF 順序、System 不可進 GRF、**2025-07-16** 客戶端／WARP0716、GRF v3／加密注意 | 本服已是 2025-07-16；**勿亂插 DATA.INI 格**（曾觸發 HotKey `MsgStrID` nil） |
| 7 | [Multi-ItemInfo](https://llchrisll.github.io/ROTPDocs/guides/multiitem/) | 拆自訂 itemInfo、覆蓋官方條目的設計 | 概念可參考；**本服不採用 SystemEN 多檔架構**，維持單一 `iteminfo_sak.lub`＋Latin1 |
| 8 | [CLS](https://llchrisll.github.io/ROTPDocs/guides/addons/cls/) | 自訂 Lua 與官方檔分離、易更新 | 若日後要「少改官方大檔」可參考；引入須 WARP／NEMO 與本服 lub 編碼相容評估 |
| 9 | [Sprite Folder](https://llchrisll.github.io/ROTPDocs/misc/spritelist/) | 韓文／ANSI 資料夾對照（`·Îºê`／`¾Ç¼¼»ç¸®`／`¾ÆÀÌÅÛ`） | 與本服 Latin-1 路徑、`KEEP_WEB_SPRITES` 規則對照時超有用 |
| 10 | [Skill Icons](https://llchrisll.github.io/ROTPDocs/guides/customs/skill_icons/)／[StateIcon](https://llchrisll.github.io/ROTPDocs/guides/addons/stateicon_patch/)／[Random Options](https://llchrisll.github.io/ROTPDocs/guides/customs/random_options/) | 自創技能圖、狀態列、隨機屬性顯示 | 對齊 `custom-skill`／`client-encoding`；SkillTreeView 等須 CP950 |
| 11 | [Contribution 編碼](https://llchrisll.github.io/ROTPDocs/misc/contribution/) | 強調 ANSI／勿自動偵測——精神同本服「勿 UTF-8 毀 resource」 | 本服更嚴：Latin1 1:1、禁止 Python big5 整檔 |
| 12 | [Lua Dependencies](https://llchrisll.github.io/ROTPDocs/misc/lua_dependencies/)／[Implementations](https://llchrisll.github.io/ROTPDocs/misc/implementations/) | 改表前知相依；查某 UI 何時進客戶端 | 本服 PACKETVER 20250716，實作表可當「要不要找某 UI 檔」索引 |

### 工具鏈（站內／週邊，非單一「Tools」頁）

| 工具 | 用途 | 本服 |
|------|------|------|
| GRF Editor | 打包／抽 GRF | 抽 `official_data`／合併進既有 GRF；禁整包重灌 patch |
| WARP／WARP0716／WARP2025／WARP2026／NEMO | Ragexe diff／session | 本服 exe 已定案；**勿未經主人同意重打 diff** |
| ClientGenerator／AdditionsGenerator／CLSGenerator.bat | 依客戶端日期產生翻譯／附加檔 | 僅在評估英翻／附加檔時參考 |
| WARPGATE | 一鍵拉 2025-07-16＋更新 | 本服客戶端已是自由仙境；勿當日常更新管線 |
| Chaos92 Custom Files Generator（Basic Setup 頁連結） | 產生自訂 lua／yml 草稿 | 產出後仍須套本服編碼／item_db／發布規則 |

## 注意事項（必守）

1. **授權／用途**：ROenglishRE README 標示 **educational only**；商業／非法使用作者不負責。資源多為 Gravity／各官方客戶端素材彙整，本服僅作補缺外觀／學習參考，勿整站複製進 skill 或公開再分發帳密相關內容。
2. **Discord 下載**：`official_data.grf`／`kro_data.grf`、各服未翻譯 item 分檔等在作者 Discord；文件站只說明、不直接掛檔。**禁止**把 Discord token／邀請私密憑證寫進本 repo 或對話記錄。
3. **與本服衝突時以本服為準**：
   - PACKETVER／客戶端：**20250716** `freero.exe`（自由仙境）
   - iteminfo：**`iteminfo_sak.lub` Big5+EUC-KR**，Latin1 改 bytes（`client-encoding`）；不是 SystemEN UTF-8／ANSI 英翻檔
   - 發布：**增量** patch＋webdata（`客戶端更新.md`）；禁止整包灌 patch、禁止未下令發布
   - DATA.INI：維持既有格數／順序；overlay 合併進 `freero_ext` 等，勿亂插格
   - 服飾發放／可用清單：以 `服飾.md`／`服飾系統.md` 為準
4. **翻譯專案 ≠ 圖檔包**：FAQ 明說翻譯專案本身不帶齊道具精靈；缺圖找 `official_data.grf`。
5. **GRF 新版本**：站上提醒 2025-07-16 後 GRF v3、2025-12-04 後加密；對舊客戶端／舊 GRF Editor 不相容——抽檔／合併前先確認工具能讀。

## 與雪花套／`official_data.grf` 的關聯

本服客戶端基底同為 **2025-07-16 kRO**；`official_data.grf` 就是站上 [Custom Official GRFs](https://llchrisll.github.io/ROTPDocs/misc/custom_officials/) 所說「kRO 沒有、從 jRO／iRO 等補的 spr／texture」。若查雪花套等跨服外觀而 **本機 `official_data.grf` 內沒有對應檔**，代表該包當前版本仍缺，需等作者 Discord 更新或另找來源——**不能**假設「有 official_data 就一定有雪花套」。

## 建議工作流（開官方資源時）

1. 先讀本檔 Top 表＋skill `rotp-docs`。
2. 缺官方外觀 → `custom_officials`＋FAQ；在 GRF 內用 EUC-KR／ANSI 路徑搜。
3. 要做頭飾／披風／技能圖 → 對應 customs 頁＋本服 `costume-items`／`custom-skill`／`client-encoding`。
4. 改完只寫 `自由仙境`；主人說「發布」才增量雙端。

## 相關本服文件／skills

| 本服 | 用途 |
|------|------|
| `客戶端更新.md`／`更新教學.md` | 增量發布 |
| `新增道具.md` | 道具＋iteminfo＋三套圖示 |
| `服飾系統.md`／`服飾.md` | Costume |
| `自創技能.md` | 自創技能全流程 |
| skill `rotp-docs` | 觸發本筆記 |
| skill `client-encoding` | Big5 iteminfo／lub |
| skill `costume-items`／`client-robe-crash` | 服飾／披風閃退 |
| skill `add-custom-item`／`custom-skill` | 新增道具／技能 |
