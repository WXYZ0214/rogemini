---
name: costume-items
description: >-
  本服 Costume 服飾：查 服飾.md 可用清單、R版匯入、精靈／AccName／grff 整合、時裝外套 robe 製作；
  披風／robe GRF 共用短版 spr 蓋過 tro 完整 act 導致 0xc0000005 集體閃退（RenderRobe 越界、尾 835）。
  Use when 服飾、Costume、時裝、頭飾精靈、AccName、grff、服飾抽獎、簽到限定服飾、Costume_Garment、披風、翅膀、transparentItem、
  freero_ext、robe spr 張數、0xc0000005、集體閃退、RenderRobe、cherryfesribbon、20539、ExceptionInfo 835.
---

# 服飾／Costume

權威說明見 **`服飾系統.md`**。可用清單見 **`服飾.md`**。  
**時裝外套（Costume_Garment）完整案例**見 **`自創.md` §八**（39082）。  
**披風集體閃退**見下方短節與 [client-robe-crash](../client-robe-crash/SKILL.md)。

## 何時用本 skill

- 查「哪些服飾能發／能穿」
- 從 R 版再匯入、或補精靈／AccName
- 改 `Costume_*` 裝備、簽到限定服飾、抽獎池
- **新增時裝外套／披風／翅膀**（走 Robe 池，非 AccName）
- **0xc0000005 集體閃退／尾 835／RenderRobe**（短版共用 spr）

## 頭飾 vs 時裝外套

| 類型 | Locations | 客戶端表 | 精靈路徑 |
|------|-----------|----------|----------|
| 頭飾 | Costume_Head_* | accessoryid + accname | `sprite\악세\` |
| **外套** | **Costume_Garment** | **spriterobeid + spriterobename + transparentItem** | **`sprite\로브\`（磁碟 `·Îºê`）** |

## 時裝外套必做（Costume_Garment）

```
- [ ] 服務端：item_db View = 獨占 ID（勿與既有 robe 衝突；勿搶 20992 的 95）
- [ ] iteminfo：ClassNum = View；costume = true
- [ ] spriterobeid.lub：ROBE_XXX = View
- [ ] spriterobename.lub：→ 資料夾名（RobeTopLayer 可選；注意勿寫 ,,）
- [ ] transparentItem.lub：{ View, 255, 255, 25500 }  ← 缺此進圖全透明
- [ ] 精靈：·Îºê\<RobeName>\ 根 spr + 全職業 act（+ spr 若台版要）
- [ ] **張數核對**（見下節）：共用根 spr ≥ act 最大 sprIndex+1；禁短版共用 spr 進優先於 tro 的層
- [ ] ACP：mirror_robe_acp.py → 煎粽\<RobeName>\罹|陴\
- [ ] 背包圖：texture + sprite\아이템\（三套名，見 add-custom-item）
- [ ] 散裝 data（DATA.INI 2=data）；不必自訂 GRF
- [ ] 同步：自由仙境 / patch / webdata / D:\rogrf；動 freero_ext 須含新 GRF
- [ ] @reloaditemdb；玩家完全重開客戶端；卸穿驗收
- [ ] 對照官方 robe（如 20992 View 95）確認四環一致
- [ ] 寫 record.md + 自創.md
```

## 披風／robe GRF 張數錯配 → 集體閃退

**元兇**：`freero_ext`（或散檔）優先層只塞**短版共用** `.spr`（無完整 act）→ 蓋過 `tro` 完整 act＋各職 spr → 高幀越界 → **`0xc0000005`**（看得見的人都當）。案例 **20539** cherryfesribbon：ext **5** 張 vs tro **9** 張。

**指紋**：路徑長 **47**；**Y=-64**／esi `0xffffffc0`；尾 **835**。

**修**：刪優先層短版共用 spr（或改成同張數）→ 查本機 `·Îºê` 散檔＋`D:\web_grf_out\web_data_*.grf` → **關 freero** 換 live GRF → 發布含新 `freero_ext.grf`。

**掃／禁**：`共用根 spr 張數 ＜ 職業 act 最大 sprIndex+1` → 禁上優先層。高危：**20525**、書包 **20575／20615／20616**、韓文舊披風。未核對張數**禁止**把「只有共用 spr、無完整 act」塞進優先於 tro 的 GRF／散檔。

細節步驟見 [client-robe-crash](../client-robe-crash/SKILL.md)；另案 act 索引過高用 `fix_robe_act_oob.py`。

## DATA.INI 多插一格 GRF → HotKey `MsgStrID` nil

**症狀**：桌面 freero 彈窗 `Lua Files\HotKey`／`HotKey.lua:135 attempt to index global 'MsgStrID' (a nil value)`（路徑像 `client/data/LuaFiles514` 是 lub 內嵌原始路徑，**多半不是 ROWEB**）。

**根因**：`MsgStrID` 由 `msgstring_*.lub`（多在 `tro.grf`）載入；`DATA.INI` **多插一格** overlay GRF（例：`freero_robe_actfix.grf` 插成第 5、總格數 11→12）會打亂 Lua 載入 → HotKey 跑到時 `MsgStrID` 仍 nil。同型：`freero_conn.grf`、黑暗祭司測試多插一格（2026-10-31／11-03）。

**修**：**不要**為 robe／連線另開新 DATA.INI 格；把 overlay **合併進既有** `freero_ext.grf`（或置換既有格），維持與可玩時相同的 GRF **格數與順序**。重測：完全重開 freero，確認無 HotKey 彈窗後再測披風。

## 一般 Costume 必做

```
- [ ] 發放只選 服飾.md「確定可用」ID
- [ ] 服務端：db/import/item_db.yml（+ tmpl）Costume 欄 + View；單一 BOM
- [ ] @reloaditemdb
- [ ] 精靈：남|여 的 spr+act；三端同步
- [ ] 重檢：python updater/check_costume_sprites.py
- [ ] 公開網頁：發布客戶端更新.bat
- [ ] 寫 record.md
```

## 顯示鏈（外套）

```
View/ClassNum → spriterobeid → spriterobename → sprite/로브/<folder>/ → transparentItem
```

## 路徑速查

| 用途 | 路徑 |
|------|------|
| 完整製作指南 | `自創.md` §八 |
| 39082 腳本 | `updater/make_39082_robe_sprite.py`、`rebuild_39082_like_20992.py`、`mirror_robe_acp.py` |
| 主清單 | `服飾.md` |
| transparentItem | `data\luafiles514\lua files\transparentitem\transparentitem.lub` |
| Robe 表 | `data\luafiles514\lua files\datainfo\spriterobeid.lub`、`spriterobename.lub` |
| 精靈（latin-1） | `data\sprite\·Îºê\<RobeFolder>\` |
| 精靈（ACP） | `data\sprite\煎粽\<RobeFolder>\` |
| grff 來源 | `C:\Users\adi\Desktop\grff\` |

## 症狀速查

| 現象 | 查 |
|------|-----|
| 選角／裝備欄有、進圖無 | transparentItem 缺 View |
| RobeNameTable nil | spriterobename 語法錯 |
| 煎粽\… 缺 spr/act | ACP 鏡像 + 職業 spr |
| 20992 外觀被改 | View 共用 |
| **集體 0xc0000005／尾 835／路徑長 47** | **優先層短版共用 spr 蓋過 tro 完整 act**（見上專節） |
| 單人披風 AV、根 spr 幀已夠 | act 索引 OOB → `fix_robe_act_oob`／overlay |
| **HotKey.lua MsgStrID nil** | **DATA.INI 多插 GRF 格**（見上專節；合併進 `freero_ext`，勿加新格） |

## 注意

- 本服已改為 Renewal（`re`）模式，會載入 `db/re/`；自訂服飾仍放 `db/import/` 覆蓋或新增。
- **純 lub／精靈／yml 不必編譯 src**（見 compile-and-deploy skill）。
- 網頁 AccName 用 `windows-1252`，勿 Big5（見 `服飾系統.md` §7）。
