# R 版 NPC 腳本繁體中文化工具

`npc/re/` 玩家可見字串（`mes`／`select`／`dispbottom`／`npctalk`／`unittalk`／`waitingroom`／
`F_Navi` 首參、以 `set .@menu$` 組出再交給 `select()` 的選單）翻成繁體中文用的半自動流程。
翻譯本身由人工逐條撰寫，腳本只負責「抽出待翻字串 → 套用 → 驗證」。

## 目錄

| 檔案 | 說明 |
|---|---|
| `lib.py` | 共用函式：解碼（UTF-8／CP950／EUC-KR）、找出玩家可見字串的 context、`needs_translation()` 白名單 |
| `extract.py` | 列出某支腳本尚未在 `tm_global.json` 的英文字串，輸出 `idx [xN] 原文` 並寫 sidecar |
| `apply.py` | 套用 `tr/<檔名>.tsv`（每行 `idx<空格>譯文`）、`--extra` 與 `--extra-file`（非 context 的字串常值），輸出 UTF-8 無 BOM＋CRLF |
| `verify.py` | 與 git HEAD（或 `--ref <commit>`）比對：骨架（去掉字串後）不變、literal 數量／context、select 冒號佈局、顏色碼集合、無 BOM／U+FFFD、純 CRLF、CP950 可編碼 |
| `mktsv.py` | 由 Python 字典檔產生 `tr/<檔名>.tsv`，並檢查字典是否剛好涵蓋 sidecar 全部條目（避免 idx 對錯）。字典可用 `{原文: 譯文}` 或 `{idx: 譯文}`（整數鍵＝sidecar 的 idx，適合長檔案逐段翻）；加 `PARTIAL = True` 可只翻一部分 |
| `zgrep.py` | 跨編碼搜尋 `npc/**/*.txt`（多數 NPC 檔不是 UTF-8，直接 grep 找不到） |
| `build_items.py` / `item.py` | 由 `db/re`＋`tools/python/db/zh-tw/itemname.txt` 產生 `items.json`，查道具台版譯名（先跑 `build_items.py`） |
| `scan2.py` / `perfile2.txt` | 全 `npc/re` 英文字串統計與各檔條數排序（僅供安排優先順序，數量為 regex 近似） |
| `tm_global.json` | 累積的「原文 → 譯文」對照（既有譯文優先，不覆蓋） |
| `extras.json` | `--extra`／`--extra-file` 的紀錄 `[行號, 舊, 新]`（同列多個相同常值時可加第 4 個值＝出現次數），供 `verify.py` 還原 HEAD 比對 |
| `tr/*.extras.json` | 該檔以 `--extra-file` 套用的非 context 字串（`showscript`、以變數拼接的選單／句子片段等） |
| `tr/*.tsv` | 各檔實際套用的譯文（審核用） |

## 流程

```bash
W=tools/繁中化_re
python3 $W/extract.py npc/re/merchants/refine.txt          # 1. 抽出待翻字串
# 2. 人工寫 $W/tr/refine.tsv：每行「idx 譯文」（或寫字典檔後執行
#    python3 $W/mktsv.py dict.py side/<sidecar>.json $W/tr/refine.tsv）
python3 $W/apply.py npc/re/merchants/refine.txt --trans $W/tr/refine.tsv \
        --extra '115|"a"|""'                               # 3. 套用（可加 --dry-run）
python3 $W/verify.py npc/re/merchants/refine.txt           # 4. 驗證（commit 前執行）
```

- `apply.py` 會擋下：譯文含 `"` 或換行、select 冒號數量改變、顏色碼集合改變、
  無法以 CP950 編碼、同檔同原文出現不同譯文。
- `--extra` 用於不在 context 內、但玩家看得到的字串常值（NPC 顯示名稱、
  腳本自行組出的選單片段、附魔效果說明、`showscript` 浮動文字、之後交給
  `npctalk` 的 `.@msg$` 等），必須是完整字串常值且在檔內（或指定行）恰好出現一次。
  數量多時改用 `--extra-file file.json`，內容為 `[[行號或 null, "舊", "新"], ...]`；
  同一行有多個相同的常值要一起替換時，加第 4 個值＝該行出現次數。
- 已存在於 `tm_global.json` 的原文不會出現在 `extract.py` 的清單裡，但 `apply.py`
  會自動套用舊譯；套用後請檢查是否符合本檔語境（必要時用 `--extra` 覆寫）。
- 譯文會被去除前後空白；中文不需靠空白斷詞，但接在數字或變數後的片段要留意
  讀起來是否通順。
- **選單分隔的冒號必須維持半形 `:`**：`select()`／`menu()` 只以 ASCII `:` 切選項
  （`src/map/script.cpp` 的 `menu_countoptions`），全形 `：` 會讓選項被合併成一個。
  `apply.py` 對 `select(...)` 內的字串會檢查冒號佈局；`--extra`／`--extra-file` 沒有 context
  可言，因此另外加了保護：半形 `:` 的數量改變就 ABORT（確實不是選單片段時才加
  `--allow-colon-change`）。括號、逗號等不影響選單，可照常全形化。
- `verify.py` 需在「尚未 commit」時執行；commit 後 HEAD 已是中文，會被誤判為 BAD，
  此時改用 `--ref <分支基底 commit>`（如 `596893a`）比對未翻譯的原始版本。

## 環境變數

- `RO_ROOT`：repo 根目錄（預設為本目錄往上三層）。
- `RO_TW_WORK`：工作目錄（預設為本目錄；`side/`、`items.json`、`leftover.txt` 會放在這裡）。

## 規則

- 只翻譯玩家可見字串；函數名、變數、標籤、指令、陣列名、顏色碼、道具 ID、
  地圖代號一律不動。
- 道具／技能／怪物名稱優先使用台版譯名（`tools/python/db/zh-tw/`、`怪物名稱對照表.md`）
  與本服既有繁中腳本的用字。
- 已是正確繁中的檔案不重翻；`npc/custom/` 自訂繁中腳本不得更動。
- 種族 `Doram` 用「喵族」（依 `npc/custom/warper.txt`）；地區 `Mora` 用「莫拉」（本服既有譯名），
  但莫拉出產的道具名稱以台版 `itemname.txt` 為準（例：Mora Hip Tea＝穆拉高山茶）。
- 編碼：UTF-8（無 BOM）＋CRLF 提交，註明「待本機轉 CP950」。
