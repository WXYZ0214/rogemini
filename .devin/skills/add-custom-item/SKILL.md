---
name: add-custom-item
description: >-
  新增或修改 RO 自訂道具：同步伺服器 item_db.yml 與自由仙境 iteminfo_sak.lub。
  Use when adding items, editing item_db, iteminfo_sak.lub, infinite potions,
  Delayconsume items, or when the user mentions 新增道具 / 道具圖示 / 蘋果圖示.
  Costume／服飾請改用 costume-items skill 與 服飾系統.md。
---

# 新增／修改自訂道具

完整細節見 `新增道具.md`。本 skill 只列必做檢查清單。自創 ASCII 圖路徑用 `updater/check_custom_item_icons.py` 驗證。

**服飾／Costume**：見 skill `costume-items` 與 **`自創.md` §八**（時裝外套完整流程）。

## 路徑

| 端 | 檔案 |
|----|------|
| 伺服器 | `db/import/item_db.yml` + `db/import-tmpl/item_db.yml` |
| 客戶端 | `C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub` |

## 檢查清單

```
- [ ] 兩邊 item_db.yml 都寫入（import + import-tmpl）
- [ ] 檢查 item_db.yml 非雙重 BOM
- [ ] iteminfo 修改前備份
- [ ] 用 Latin1 改 iteminfo（見 client-encoding skill）
- [ ] 優先複製現有道具的 resource name，勿自造
- [ ] 若自造 ASCII 資源名（如 rift_390XX）：BMP／SPR 必須寫入韓文、**Windows CP950（MultiByteToWideChar，含 U+F6F4）**、網頁 Latin-1 三套資料夾；禁止 Python decode("cp950") 的む名
- [ ] 自創圖寫入 自由仙境\data；**主人下令發布時**才**只複製本次變更**到 htdocs\patch\data（禁止整包覆蓋 patch）
- [ ] 跑 `python updater/check_custom_item_icons.py`（必要時加 `--fix`），確認 CreateFileA=OK 且 CRITICAL 缺檔=0
- [ ] （主人下令發布時）再跑 `updater/發布客戶端更新.py`（增量）＋`發布網頁說明補丁`（webdata）；見 `客戶端更新.md`
- [ ] 插入點在完整 `},` 之後，未截斷前一筆
- [ ] 搜尋描述用 `, identifiedDescriptionName`
- [ ] **會給 P點嗎？** Script 直接含 `#CASHPOINTS`／`#KAFRAPOINTS` → 自動被 GM 封鎖；**間接給**（callfunc、兌換成點數券、箱子開出點數券／禮盒、集字兌換）→ 加進 `src/map/atcommand.cpp` `atcommand_nocash_itemlist[]`，主人同意後重編（見 `.cursor/rules/gm-no-cash.mdc`、`GM指令清單.md`）
- [ ] 測服 `@reloaditemdb`（不必重啟 map）；正式須主人下令，依 `prod-partial-sync.mdc`＋`prod-hot-reload.mdc`；玩家需更新/重啟客戶端
- [ ] 客戶端檔（iteminfo、圖）只改本機 `自由仙境`；**主人下令發布**才進 patch＋webdata 雙端
- [ ] 寫入 record.md；必要時更新 新增道具.md
- [ ] **同步寫入 `自創.md`**（ID、名稱、AegisName、Type、備註＋變更紀錄）
```

## 伺服器範例骨架

```yaml
- Id: 390XX
  AegisName: Example_Item
  Name: 範例道具
  Type: Delayconsume   # 無限不消耗用此類型
  Buy: 0
  Weight: 50
  Flags:
    NoDrop: true
    NoTrade: true
    NoSell: true
    NoCart: true
    NoStorage: true
    NoGuildStorage: true
    NoMail: true
    NoAuction: true
  Script: |
    // ...
```

## BOM 檢查

```powershell
$bytes = [System.IO.File]::ReadAllBytes("db\import\item_db.yml")
($bytes[0..5] | ForEach-Object { $_.ToString("X2") }) -join " "
# 正常: EF BB BF 23 ...
```

## 常見失敗

- 蘋果圖示 / Unknown Item → resource name 壞掉或定義被截斷
- 自訂道具全消失 → 雙重 BOM
- Resource File Loading fail（iteminfo 壞掉）→ 用 big5 codec 改過 iteminfo
- Resource File Loading fail（路徑亂碼、背包圖）→ 桌面 UI 資料夾必須用 Windows `MultiByteToWideChar(950)` 名（含 `U+F6F4`），勿用 Python `decode("cp950")` 的 `む`；見 `新增道具.md`「自創圖示三套資料夾名」
