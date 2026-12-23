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
- [ ] 用 Latin1 改 iteminfo（見 client-encoding skill）；標題勿變 ?????
- [ ] 優先複製現有道具的 resource name **位元組**，勿自造；**禁止**把 DisplayName（如「寶物轉蛋」）寫進 ResourceName
- [ ] 若自造 ASCII 資源名（如 rift_390XX）：BMP／SPR 必須寫入韓文、**Windows CP950（MultiByteToWideChar，含 U+F6F4）**、網頁 Latin-1 三套資料夾；禁止 Python decode("cp950") 的む名
- [ ] 自創圖寫入 自由仙境\data；**主人下令發布時**才**只複製本次變更**到 htdocs\patch\data（禁止整包覆蓋 patch）
- [ ] 跑 `python updater/check_custom_item_icons.py`（必要時加 `--fix`），確認 CreateFileA=OK 且 CRITICAL 缺檔=0
- [ ] **插入前一筆結尾必須是 `},`（不是只有 `}`）**；否則 CItemInfoMgr 報 `'}' expected … near '['`
- [ ] **欄位名對照同類型正確條目**：`slotCount`／`costume`（禁 `tslotCount`／`tcostume`）；數字勿變字串；缺欄會變 `itemID:0`
- [ ] **禁止留下 `[{iid}]`**：插入後 Latin1 搜確認無字面 `[{iid}]`／`["{iid}"]`／未替換 `{iid}`（會變 `itemID:0`）
- [ ] **發布前** `luac 5.1.4 -p` 對本機 iteminfo（exit 0）
- [ ] （主人下令發布時）再跑 `updater/發布客戶端更新.py`（增量）＋`發布網頁說明補丁`（webdata）；見 `客戶端更新.md`（禁只發 patch）
- [ ] 搜尋描述用 `, identifiedDescriptionName`；**批次改大量條目時須用大括號深度配對**（禁寫死 `\t\t},` 或 `\t\tcostume =`，舊條目可能只有單 tab），並驗證每筆皆保有 `identifiedDisplayName`／`identifiedResourceName`／`identifiedDescriptionName`
- [ ] **轉蛋／箱子腳本**：必須用 `Type: Delayconsume`＋先 `checkweight` 再 `delitem`，避免背包滿或超重吞箱；若為限時商城商品，於 `db/import/item_cash.yml` 加上 `# BEGIN_...`／`# END_...` 標記並建立自動下架排程
- [ ] **會給 P點嗎？** Script 直接含 `#CASHPOINTS`／`#KAFRAPOINTS` → 自動被 GM 封鎖；**間接給**（callfunc、兌換成點數券、箱子開出點數券／禮盒、集字兌換）→ 加進 `src/map/atcommand.cpp` `atcommand_nocash_itemlist[]`，主人同意後重編（見 `.cursor/rules/gm-no-cash.mdc`、`GM指令清單.md`）
- [ ] 測服 `@reloaditemdb`（不必重啟 map）；正式須主人下令，依 `prod-partial-sync.mdc`＋`prod-hot-reload.mdc`；玩家需更新/重啟客戶端
- [ ] 客戶端檔（iteminfo、圖）只改本機 `自由仙境`；**主人下令發布**才進 patch＋webdata 雙端
- [ ] 寫入 record.md；必要時更新 新增道具.md
- [ ] **同步寫入 `自創.md`**（ID、名稱、AegisName、Type、備註＋變更紀錄）
- [ ] **要進自動輔助／懸浮窗？** 若 Script 用 `itemskill`（無明文 `sc_start`，如暗水 `ENCHANTARMS`）或新 SC／EFST（如九轉／大還丹）：須改 `pc_autofarm_is_assist_sc`／`assist_item_sc`＋`vip_autofarm` known／buff＋FreeRO_UI，**並編譯** map／DLL；只改 item_db／iteminfo 不夠。詳見 `自動練功系統.md`、`新增道具.md`
```

## iteminfo 寫入後速查（詳見 client-encoding）

| 症狀 | 先查 |
|------|------|
| `'}' expected (to close '{' at line 4) near '['` | **上一筆**結尾是否缺逗號（`}`→應 `},`） |
| `1st argment is must number [itemID:0]` | **先搜**字面 `[{iid}]`／`{iid}`；再查欄位名／型別（`slotCount`／`costume` 等） |
| 標題 `?????` | 未走 Latin1／CP950 |
| `Resource File Loading fail`（`…\collection\….bmp`） | ResourceName 是否誤用**顯示名**；應對齊可顯示同類的 EUC-KR／ASCII resource；自造 `rift_*` 查三套資料夾缺圖 |

修完：`luac 5.1.4 -p` → 主人下令 **patch＋webdata** 雙端。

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
- Resource File Loading fail（`collection\中文名.bmp`）→ ResourceName 誤填顯示名；改對齊既有同類 EUC-KR／`rift_*` resource
- CItemInfoMgr `'}' expected … near '['` → 前一筆缺 `},`（見上表／client-encoding 故障速查）
- CItemInfoMgr `itemID:0`／`1st argment is must number` → **先查** `[{iid}]` 模板殘留；再查欄位名／型別錯
