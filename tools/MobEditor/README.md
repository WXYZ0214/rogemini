# 自由仙境 MobEditor（免安裝魔物編輯器）

測服用桌面工具：編輯 `mob_db`、地圖生怪、**道具資料庫（item_db import）**。不自動 `@reload`、不部署開服。

## 怎麼啟動

### 方式 A：雙擊 bat（推薦開發／本機）

1. 雙擊 `tools\MobEditor\run_mob_editor.bat`
2. 依賴：系統已裝 **Python 3**＋標準庫 **tkinter**＋**PyYAML**  
   - 檢查：`python -c "import tkinter,yaml"`  
   - 若缺 PyYAML：`pip install PyYAML`

### 方式 B：打包後的 exe

1. 若已建置：雙擊 `tools\MobEditor\dist\MobEditor\MobEditor.exe`（或 `release\MobEditor.exe`）
2. 建置：在本目錄執行 `.\build_exe.ps1`，再執行 `.\sign_exe.ps1`（自簽）

### 伺服器根目錄

- exe／bat 會自動往上找含 `db/` 的伺服器根（測服：`Pandas-1.2.4`）
- 找不到會跳出對話框請你手選；頂部也可改路徑後按「重新載入」

## 目錄結構

```
tools/MobEditor/
  run_mob_editor.bat      ← 雙擊啟動（Python）
  requirements.txt
  README.md
  build_exe.ps1           ← PyInstaller onedir
  sign_exe.ps1            ← 自簽代碼簽名
  mob_editor/             ← 原始碼
    app.py                ← tkinter 主介面
    mob_db.py             ← YAML 載入／合併／存刪
    spawn_db.py           ← 生怪腳本
    item_db.py            ← pre-re＋import 道具名稱（掉落顯示）
    item_edit.py          ← 道具載入／合併／寫入 import
    item_tab.py           ← 「道具資料庫」分頁 UI
    drops_conf.py         ← 讀 conf/battle/drops.conf 倍率
    fields.py / paths.py / report.py
  dist/MobEditor/         ← 建置產出（若有）
```

## 功能摘要

| 功能 | 說明 |
|------|------|
| 清單 | 載入 `db/pre-re/mob_db.yml`＋`db/import/` 內 `Type: MOB_DB` 的 yml；同 Id 後載入覆寫前載入 |
| 搜尋 | 輸入即過濾 Name／JapaneseName／AegisName／Id |
| 來源標示 | 僅 pre-re／僅 import／兩者 |
| 表單 | map 實際會 parse 的欄位＋繁中說明／預設提示 |
| 列舉繁中 | Size／Race／Element／Class 下拉顯示繁中（YAML 仍存英文鍵） |
| Modes／RaceGroups | 勾選顯示繁中標籤（內部鍵仍英文） |
| Drops／MvpDrops | 可增刪列；顯示道具 **ID＋繁中名**；Rate／基礎％／預估實際％；標籤繁中 |
| 掉落倍率 | 啟動時讀 `conf/battle/drops.conf` 的 `item_rate_*`（**100＝1倍**）；可手動改倍率即時重算％；**存檔只寫原始 Rate** |
| 儲存 | 必選 IMPORT 或 PRE-RE；**新增整隻一律 IMPORT** |
| 刪除 | 僅 import→刪；兩者→只刪 import；僅 pre-re→按鈕禁用 |
| 生怪 | (A) 選地圖改數量／座標／時間；(B) 選魔物列出現地圖再改 |
| 生怪雙擊 | **雙擊**生怪清單列 → 切到「魔物資料庫」並載入該 MobId |
| **道具資料庫** | 第 4 分頁：合併 pre-re＋import；**只寫** `db/import/item_db.yml`；Flags／Trade／Delay／Stack／Script／Jobs 等；掉落反查；不改 iteminfo、不自動 `@reloaditemdb` |
| 客戶端名稱 | **本版不做** |

### 道具資料庫（重點）

- **寫入**：永遠 `db/import/item_db.yml`（官方道具＝import 覆寫；不改 pre-re 大檔）
- **不寫**：`iteminfo_sak.lub`、圖示、`自創.md`（新增後請自己補）
- **生效**：測服自行 `@reloaditemdb`
- **建議測法**：改某筆測試 Buy → 存 → 用文字編輯器看 import → `@reloaditemdb`

## 掉落％怎麼算（重要）

本服 `conf/battle/drops.conf`（測服實際）：

- `item_rate_common: 300` → **3 倍**（尺度：**100＝1倍**，不是「max1000」那種刻度）
- `item_drop_common_min: 1`／`item_drop_common_max: 10000` → **絕對 Rate** 上下限（不是倍率）

公式（`item_logarithmic_drops: no` 時的線性）：

```
基礎％     = 資料庫 Rate ÷ 100          （例 Rate 7000 → 70.00%）
調整後Rate = clamp(資料庫Rate × 倍率÷100, min, max)
預估實際％ = 調整後Rate ÷ 100
```

例：Jellopy Rate=7000、普通倍率 300 → 調整後 21000 但 clamp 到 max 10000 → **預估 100.00%**。

若你心中的「max1000」是指**倍率**可手動在 UI 改（例如填 1000＝10倍）；若指絕對 Rate 上限，本服 conf 是 **10000**。預估％會依道具 Type（治癒／裝備／卡片…）與魔物是否 Boss／MVP 自動選對應 `item_rate_*`；也可在倍率欄強制覆寫後按「套用／重算％」。

## 存檔後顯示完整路徑（重要）

每次成功**儲存魔物／刪除 import／改生怪**後，會跳出對話框列出本次寫入／刪改的**完整絕對路徑**，例如：

```
C:\Users\adi\Desktop\Pandas-1.2.4\db\import\mob_db.yml
```

並提供「一鍵複製路徑清單」到剪貼簿，方便你對照複製到正式開服（`開服` 目錄）。工具本身**不會**自動部署開服。

## 依賴繞過說明

- 原先建議 PySide6／ruamel.yaml；本機 pip 曾因 PowerShell 把 WARNING 當錯誤、或套件下載中斷而失敗。
- **現行方案**：只用 **tkinter（內建）＋ PyYAML（你環境已有）**，雙擊 bat 即可跑，不強制裝 PySide6。
- exe 打包用 PyInstaller 一併塞入 PyYAML，玩家端免裝 Python（若你有產出 dist）。

## 若 exe 被 Windows 封鎖／SmartScreen

自簽仍可能被擋：

1. 對檔案右鍵 → 內容 → 若有「解除封鎖」請勾選 → 套用  
2. 或：SmartScreen「仍要執行」  
3. 本機建置後可用 `sign_exe.ps1` 自簽（不保證消除警告）  
4. 自簽憑證未進「信任的根憑證」時，`Get-AuthenticodeSignature` 可能顯示 `UnknownError`／「根憑證不受信任」——屬預期；仍表示檔案已掛上簽章

## 已知限制

- **YAML 註解**：以「單筆 entry 文字置換」寫回，檔案其餘註解／Header 多半保留；被置換的那一筆本身註解不保證保留；鍵順序會依編輯器輸出重排。
- `db/import/mob_db_boss_mvp_scale.yml` 等後載入的 MOB_DB 會合併進顯示；儲存 IMPORT 預設寫入 `db/import/mob_db.yml`。若 scale 檔仍覆寫同 Id 欄位，遊戲內仍以伺服器 Footer 載入順序為準（scale 在後）。
- 不自動 `@reloadmobdb`／不重啟 map／不部署開服。
- 生怪只掃 `npc/pre-re/mobs`、`npc/custom/mobs` 的 `monster`／`boss_monster` 行；編碼自動偵測 UTF-8／CP950。
- 不編輯客戶端魔物名稱。
- 預估掉落％未計入 VIP／地圖 flag／個人掉寶加成／`mob_item_ratio` 等即時修正。

## 開發者快速自測

```powershell
cd C:\Users\adi\Desktop\Pandas-1.2.4\tools\MobEditor
python -c "from mob_editor.mob_db import MobDatabase; from pathlib import Path; d=MobDatabase(Path(r'C:\Users\adi\Desktop\Pandas-1.2.4')); d.load(); print(len(d.records), d.get(1001).data.get('Name'))"
python -c "from mob_editor.item_db import ItemDatabase; from pathlib import Path; i=ItemDatabase(Path(r'C:\Users\adi\Desktop\Pandas-1.2.4')); i.load(); print(i.resolve('Jellopy'))"
python -c "from mob_editor.drops_conf import load_drop_rate_settings; from pathlib import Path; s=load_drop_rate_settings(Path(r'C:\Users\adi\Desktop\Pandas-1.2.4')); print(s.estimate(7000))"
python -m mob_editor
```
