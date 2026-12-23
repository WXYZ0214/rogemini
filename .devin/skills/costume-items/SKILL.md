---
name: costume-items
description: >-
  本服 Costume 服飾：查 服飾.md 可用清單、R版匯入、精靈／AccName／grff 整合、時裝外套 robe 製作。
  Use when 服飾、Costume、時裝、頭飾精靈、AccName、grff、服飾抽獎、簽到限定服飾、Costume_Garment、披風、翅膀、transparentItem.
---

# 服飾／Costume

權威說明見 **`服飾系統.md`**。可用清單見 **`服飾.md`**。  
**時裝外套（Costume_Garment）完整案例**見 **`自創.md` §八**（39082）。

## 何時用本 skill

- 查「哪些服飾能發／能穿」
- 從 R 版再匯入、或補精靈／AccName
- 改 `Costume_*` 裝備、簽到限定服飾、抽獎池
- **新增時裝外套／披風／翅膀**（走 Robe 池，非 AccName）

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
- [ ] ACP：mirror_robe_acp.py → 煎粽\<RobeName>\罹|陴\
- [ ] 背包圖：texture + sprite\아이템\（三套名，見 add-custom-item）
- [ ] 散裝 data（DATA.INI 2=data）；不必自訂 GRF
- [ ] 同步：自由仙境 / patch / webdata / D:\rogrf
- [ ] @reloaditemdb；玩家完全重開客戶端；卸穿驗收
- [ ] 對照官方 robe（如 20992 View 95）確認四環一致
- [ ] 寫 record.md + 自創.md
```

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

## 注意

- Pre-Re 不載入 `db/re/`；要用須 import。
- **純 lub／精靈／yml 不必編譯 src**（見 compile-and-deploy skill）。
- 網頁 AccName 用 `windows-1252`，勿 Big5（見 `服飾系統.md` §7）。
