---
name: client-encoding
description: >-
  安全編輯自由仙境 Big5+EUC-KR／CP950 客戶端檔（iteminfo_sak.lub、titletable.lub、
  SkillTreeView.lub／skilltreeview.lua）。
  Use when editing iteminfo, titletable, SkillTreeView, skilltreeview, PrivateAirplane lub,
  client Big5, CP950, resource name, skill tab mojibake, fixing apple icon /
  Resource File Loading fail, CItemInfoMgr, '}' expected near '[', or
  itemID:0 / 1st argment is must number.
---

# 客戶端編碼安全編輯

適用（中文顯示文字皆 **CP950／Big5**；resource 路徑常混 **EUC-KR**）：

| 檔案 | 路徑（本機 `自由仙境`） |
|------|-------------------------|
| `iteminfo_sak.lub` | `System\iteminfo_sak.lub` |
| `titletable.lub` | `data\luafiles514\lua files\datainfo\titletable.lub` |
| **`SkillTreeView.lub`**／**`skilltreeview.lua`** | `data\luafiles514\lua files\skillinfoz\` |
| 其他含中文的 `.lub`／`.lua` | 同思路；勿當 UTF-8 存 |

## 絕對禁止

- Python `decode('big5')` / `encode('big5')` 整檔改寫
- 一般 UTF-8 編輯器直接存檔覆蓋上述檔
- `Set-Content -Encoding utf8`／IDE「另存 UTF-8」寫入含中文的 SkillTreeView／iteminfo／titletable

## iteminfo 故障速查（CItemInfoMgr・2026-11-07）

### 1）語法錯：`'}' expected (to close '{' at line 4) near '['`

- **完整訊息例**：`System\iteminfo_Sak.lub:NNNNN: '}' expected (to close '{' at line 4) near '['`
- **根因**：插入新 ID（如 `39472`）時，把**前一筆**（如 `[39136]`）結尾的 `},` 寫成 `}`，缺逗號；Lua 在下一筆 `[新ID]` 爆掉。報行號常指新 ID，真正壞在**上一筆**。
- **最快定位**：開報錯行號附近找 `[ID]`；往上檢查**前一筆**結尾是 `},` 還是只有 `}`。
- **修法**：備份 → Latin1 1:1 **只補該處逗號** → `luac 5.1.4 -p` 驗證 → 主人下令後 **patch＋webdata** 雙端重發；提醒玩家再跑更新器。

### 2）執行期錯：`error found :1st argment is must number [itemID:0]`

- **完整訊息**：`error found :1st argment is must number [itemID:0]`
- **優先搜（2026-11-07 實例）**：Latin1 搜字面 **`[{iid}]`**／`["{iid}"]`／未替換的 `{iid}`。插入多筆時模板沒換成真實 ID（例 **39473～39476** 留下 4 筆 `[{iid}]`），`AddItem` 收到非數字鍵 → itemID:0。**不是**鄰近 ID 欄位錯。修法：改成 `[真實ID]` → `luac -p` → 雙端重發。
- **常見因（欄位）**：新條目欄位名／型別錯（例：誤寫 `tslotCount`／`tcostume` 而非 `slotCount`／`costume`）、數字欄變成字串、標題亂碼、缺必要欄；客戶端用 itemID **0** 去查。
- **最快定位**：① 先搜 `[{iid}]`／`{iid}`；② 再對照同類型正確條目（轉蛋／Etc）逐欄核對**剛插入的 ID**（`slotCount`／`ClassNum`／`costume`／`identifiedResourceName` 等）。
- **修法**：Latin1 最小位元組修正後再發布（同樣雙端）。

### 3）標題變成 `?????`

- **根因**：插入時用 UTF-8／Python big5 整檔等方式寫中文標題。
- **修法**：必須走下方 Latin1／`T("…")`（CP950 bytes）；禁止整檔 UTF-8 存回。

### 4）`Resource File Loading fail`（collection／item 路徑）

- **完整訊息例**：`Resource File Loading fail` + `嶙溫楢攪　槍蝶\collection\寶物轉蛋.bmp`（資料夾亂碼＝`유저인터페이스` 被 ACP950 解讀；檔名才是重點）。
- **常見因 A（2026-11-07）**：`identifiedResourceName`／`unidentifiedResourceName` **誤填顯示名**（如 CP950「寶物轉蛋」），應複製**能正常顯示的同類道具**的 ResourceName **位元組**（例 39121→EUC-KR `독속성알`／hex `b5b6bcd3bcbabecb`），禁止用中文 DisplayName 當 resource。
- **常見因 B**：自造 ASCII resource（`rift_*`）但缺三套資料夾圖 → 見 `新增道具.md`「自創圖示三套資料夾名」；桌面 UI 名含 `U+F6F4`，勿用 Python `む`。
- **修法**：Latin1 對照好條目改 ResourceName；缺圖則補三套 collection／item（必要時 spr／act）→ `luac -p` → 雙端重發。

### 5）只改到 `unidentifiedDescriptionName`／大括號配對偏差（2026-12-07 血淚）

- **症狀 A（遊戲內仍顯示舊說明）**：78 件自創影子裝曾只改到 `unidentifiedDescriptionName`，導致遊戲內已鑑定裝備（`identifiedDescriptionName`）仍顯示舊版數值。**任何說明更新必須確認寫入 `identifiedDescriptionName`**（搜尋務必用 `, identifiedDescriptionName = {`）。
- **症狀 B（`attempt to concatenate field 'identifiedDisplayName' (a nil value)`）**：在 `main()` 第 623343 行附近報錯，通常是批次修改 `iteminfo_sak.lub` 時寫死雙 tab（如 `\n\t\t},` 或 `\t\tcostume =`），但部分舊條目（如 `39100`）為**單 tab**（`\n\t},`／`\tcostume =`），導致範圍截錯吃掉鄰近條目的 `identifiedDisplayName`。
- **防呆做法**：批次改動 `iteminfo_sak.lub` 時必須使用**大括號深度配對**（跳過字串內字元與 `\"` 跳脫）定位每個 `[ID] = { ... }`，改完逐筆驗證該條目同時保有 `identifiedDisplayName =`、`identifiedResourceName =`、`identifiedDescriptionName = {` 且大括號平衡。

### 6）自訂隨機屬性（Random Option）雙端同步

- 服務端 `db/import/item_randomopt_db.yml` 新增自訂 ID（如 `302` 減固詠）後，客戶端須同步更新：
  - `data\luafiles514\lua files\datainfo\enumvar.lub`（＋ `EnumVar.lub`）：新增常數並順延 `EnumVAR_LAST`
  - `data\luafiles514\lua files\datainfo\addrandomoptionnametable.lub`（＋ `AddRandomOptionNameTable.lub`）：CP950 顯示字串
- 服務端執行 `@reloaditemdb` 即會連同 `item_randomopt_db.yml` 與 `item_cash.yml` 一併重載；客戶端須發布 **patch＋webdata 雙端**。

### 安全修法／雙端／禁止（速記）

| 做 | 不做 |
|----|------|
| 先備份；Latin1 1:1；最小改動 | 整檔 UTF-8／Python `big5` 解編碼 |
| `luac 5.1.4 -p` 通過再發布 | 只發桌面 patch、漏 webdata |
| 主人下令：patch＋webdata；玩家跑更新器 | 與他 agent 搶改同一份 iteminfo（先協調） |

新增道具寫入檢查見 `add-custom-item` skill。

## 正確方式（Latin1 1:1）

```powershell
$path = "C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub"
# SkillTreeView 例：
# $path = "C:\Users\adi\Desktop\自由仙境\data\luafiles514\lua files\skillinfoz\SkillTreeView.lub"
Copy-Item $path "$path.backup_$(Get-Date -Format 'yyyyMMdd')"
$bytes = [System.IO.File]::ReadAllBytes($path)
$latin1 = [System.Text.Encoding]::GetEncoding("ISO-8859-1")
$big5 = [System.Text.Encoding]::GetEncoding(950)
$text = $latin1.GetString($bytes)
function T($s) { $latin1.GetString($big5.GetBytes($s)) }

# 搜尋/替換中文時用 T("...")
# 寫回：
$newBytes = $latin1.GetBytes($text)
[System.IO.File]::WriteAllBytes($path, $newBytes)
```

## 搜尋陷阱

```powershell
# 正確
$block.IndexOf(", identifiedDescriptionName = {")
# 錯誤（會命中 unidentified...）
$block.IndexOf("identifiedDescriptionName = {")
```

## 稱號 titletable.lub

- 路徑：`自由仙境\data\luafiles514\lua files\datainfo\titletable.lub`
- Big5 寫入；改完**重啟客戶端**（不是只重啟伺服器）
- 詳見 `AGENTS.md` 稱號章節

## SkillTreeView（技能欄分頁・血淚）

- 分頁標籤（「初學者」「1轉職業」等）必須維持 **CP950** bytes
- UTF-8 誤存 → 左側分頁變「穠機職？」類 **mojibake**（高位元組被拆成 C2/C3…）
- 掛自創技：優先只改 `FR_*` 常數／格位數字；中文標籤能不動就不動
- 壞了可對照好檔：`D:\rogrf\data\luafiles514\lua files\skillinfoz\SkillTreeView.lub`（已發布且 MD5 可信時）
- 改完**重開 freero**，確認分頁中文正常（見 `custom-skill` skill）

## 驗證

用 Latin1 讀回後，以 Big5 解碼顯示區塊；比對 `identifiedResourceName`／分頁中文字串 bytes 與備份（或 `D:\rogrf`）一致。

## 自創圖資料夾名（桌面 vs 網頁）

自造 ASCII resource name 時，同一組 CP949 bytes 在磁碟上是三個不同資料夾。只建韓文 `아이템`／`유저인터페이스`，繁中 Windows 的 `freero.exe` 會彈 `Resource File Loading fail`。完整表、Python 算法、檢查清單見 `新增道具.md`「自創圖示三套資料夾名」。

| 用途 | 韓文 Unicode | 桌面 Windows CP950（freero `CreateFileA`） | 網頁 Latin-1 |
|------|--------------|---------------------------------------------|--------------|
| 掉落 spr/act | `아이템` | `嬴檜蠱` | `¾ÆÀÌÅÛ` |
| 背包／說明 bmp | `유저인터페이스` | `嶸盪檣攪`＋`U+F6F4`＋`檜蝶`（勿用 Python `む`） | `À¯ÀúÀÎÅÍÆäÀÌ½º` |

桌面名必須用 `MultiByteToWideChar(950)` 計算，見 `新增道具.md`「自創圖示三套資料夾名」。
