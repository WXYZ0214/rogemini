# 專案規則（所有 AI / CLI 必讀）

> 本檔案定義此專案的開發規則與文件維護規範，所有 AI 模型（Devin、Cursor、Arena、Grok、AGY、Windsurf 等）和 CLI 工具都必須遵守。

> **多 AI 協作：總規則只有本 repo 根目錄的 `AGENT_RULES.md` + 本檔 `AGENTS.md` 這一份；`.cursor`/`.devin` 內勿再放第二份 AGENTS。先讀 `AGENT_RULES.md` → 再讀本檔；專題在 `.cursor/rules/*.mdc`、步驟在 `.cursor/skills/`；`.devin/` 僅 Devin 鏡像。Arena 只讀 GitHub 根目錄 MD（須 push）。叫 AI 時建議用絕對路徑：`C:\Users\adi\Desktop\Pandas-1.2.4\AGENT_RULES.md` 與同目錄 `AGENTS.md`。2026-11-01 已放棄黑暗祭司新職業，只留圖檔。**

## VIP 新制（老闆 2026-10-24 決定）

- VIP 不再分等級，只分普通玩家和 VIP。
- 普通玩家擁有原 VIP3 的全部功能（包含 VIP1、VIP2）。
- VIP 等於原 VIP5 的全部福利。
- VIP 只能在商城用 P 點買 V5 卡：7 天 350、15 天 600、30 天 1000。其他 V4、V5 商品下架，充值不再送 VIP。
- 已有永久 VIP4 或 VIP5 的玩家，保持永久 VIP。
- 贊助 6000、累儲 10000 和 20000 改送永久 VIP；累儲時已經是 VIP 的人，改送原本的 +9 裝備。
- 程式已上線，現行採二分制（`>= 4` 為 VIP、其餘為一般玩家），詳見 `VIP系統.md`。
- 詳細見 `record.md` 最上方「重要規則」與 `.cursor/rules/vip-rules.mdc`；需求書在桌面 `arena_vip_prompt.txt`。

## 核心約束

- 不確定需求先問主人（adi），不猜測意圖
- **未經主人明確下令禁止自行編譯（必守）**：修改完代碼／腳本／專案後，先向主人回報修改內容與影響，**只有主人明確說「編譯」時才可執行編譯**。主人未下令前嚴禁自行觸發任何編譯（包含 `安全編譯.ps1`、MSBuild、`build.bat` 或任何 build 工具）。
- **程式變更必記 MD5 與待上線標記（必守）**：Cursor 或 AGY 編譯新程式（.exe）後，**必須在 `record.md` 清楚記錄：改了什麼、新程式的 MD5、測試狀況，並註明「待上線」（或「待維護上線（YYYY-MM-DD 18:00）」）**。每天維護前會比對測試服與正式服程式；**凡沒寫在 `record.md` 的新程式，維護時一律不自動換上正式服**，只會在維護前向主人提示「發現新版本」等待主人點頭。有寫在 `record.md` 且標明「待上線」的項目才會在 18:00 例行維護時同步。
- **不確定施作應在測試服（Pandas-1.2.4）還是正式服（開服）時，必須先問主人，不可自行揣測**；預設改 Pandas，部署開服須主人明確下令（詳見 `prod-dev-environments.mdc`）
- **編譯不可吃滿 CPU（必守）**：**一律**用 `powershell -NoProfile -ExecutionPolicy Bypass -File .\安全編譯.ps1`（`/m:2`＋`/p:CL_MPCount=1`＋低優先權），**禁止**直接呼叫 MSBuild。只加 `/m:2` 不夠：vcxproj 開了 `/MP`，每個專案仍會吃滿全部核心。編測服時玩家／本機可能正在玩，限核是為避免遊戲 LAG。詳見 `規則.md`、`compile-deploy.mdc`
- **客戶端瘦身（必守）**：本機 `自由仙境` 的 `data\sprite\·Îºê`、`¾Ç¼¼»ç¸®` 與 `KEEP_WEB_SPRITES.flag` **必須保留、禁止在本機跑 `CleanWebSprites.bat`**；玩家端（patch／filelist／rogrf／安裝包）**不得有 flag、不列這兩資料夾**；所有 `.bat` 一律純 ASCII，要讓玩家刪檔只改 `DeleteList.txt`。**`freero.exe` 只讀 `DATA.INI` key `0`～`9`（最多 10 支 `.grf`；key 0＝最高優先；`10=`／`11=` 永不讀取，散檔 `data\` 資料夾由 exe 固定優先讀、與 DATA.INI 無關）**；2026-12-22 合併 free＋Pattle＋freero_locale 為 `freero_mix.grf`，現用 `0`～`7`，剩 2 格；新增地圖或外觀資源優先合併進既有 GRF（如 `freero_ext.grf`／`freero_mix.grf`），**禁止**把 `data` 寫進 key 0～9（資料夾會被當 GRF 載入）。詳見 `.cursor/rules/client-slim-web-sprites.mdc`、`客戶端更新.md`。
- **正式服熱重載**：只能主控台逐檔 `@reloadnpcfile`／`@unloadnpcfile`＋`@loadnpc`（`tools\console_reload.py` 複製到 `%TEMP%` 用），**禁止全域 `@reloadscript`**（會重置綿綿島、副本、道館、活動計時器）。詳見 `.cursor/rules/prod-hot-reload.mdc`
- **局部同步到開服**：不可用 `部署到開服資料夾.ps1`；備份→MD5 三方比對→位元組複製；`開服\npc\scripts_custom.conf` 只能逐行改；換 exe 前正式進程須已停。詳見 `.cursor/rules/prod-partial-sync.mdc`
- **新程式沒寫 record 不自動上正式（必守）**：編譯後立刻在 `record.md` 寫「改了什麼、新 exe MD5、測好沒有、**待上線**」。18:00 維護只同步有這一行的程式；沒寫只會回報「發現新版本」、等主人點頭。詳見 `.cursor/rules/prod-exe-pending.mdc`
- **NPC 腳本改完必自檢＋模擬（必守，2026-12-15）**：新增／修改 `npc/**/*.txt` 後，須依 `.cursor/rules/npc-script-selfcheck.mdc` 做編碼檢查、載入確認 OnInit／無 parse、並模擬 ESC／登入彈窗／負重／取消等路徑；**一次發多件須合併 `checkweight`、失敗整筆不發也不寫旗標**（見該規則第 4 點與模擬表）；**未通過不得同步正式或宣稱已生效**（防視窗一閃消失、parse 後仍公告、ESC 留下隱身等）。
- ⛔ **`npc/**/*.txt` 是 Big5／CP950＋CRLF，禁止用任何 UTF-8 讀寫工具寫入（所有 AI 都適用）**：
  - 禁止：Cursor `StrReplace`／`Write`、編輯器開檔後存檔／另存、Python 預設 `open(...,'w')`／`read_text()`→`write_text()`、PowerShell `Set-Content`／`Out-File`／`Get-Content`→再寫回等任何「先解碼成文字再存」的方式。**只讀也要用位元組或 `Read`／`Grep` 這類不會存檔的工具**，不要用編輯器分頁開來看。
  - 修改只能用位元組方式（PowerShell `ISO-8859-1` 讀寫＋中文 `GetEncoding(950).GetBytes()`；或 Python `open(path,'rb')` bytes 替換＋`.encode('cp950')`），先備份 `.bak_*`。
  - 改後必驗：`EF BF BD`（FFFD）＝0、無 BOM、單獨 LF 沒增加、CP950 可解；或直接跑 `python tools\check_npc_encoding.py <檔>`。不合格就從備份／正式服同版位元組還原。
  - Cursor 已裝 hook（`.cursor/hooks.json`）：AI 用編輯工具寫 npc txt 會被擋、Shell 碰到 npc txt 會自動驗；`.vscode/settings.json` 已把 npc txt 固定 cp950。其他 AI（Grok／Devin／Windsurf…）沒有這層保護，更要自律。
  - **`攻城掠地.txt` 已被存成 UTF-8 損壞 7 次**（10-03 多次、10-07、10-08、10-10、10-12 23:59、10-15 23:39；每次都要從備份／正式服還原）。最近兩次都發生在 **Cursor 重新啟動（自動更新）後 10～13 秒、同一秒內一次寫回約 10 個檔**，主人沒開這個檔、也查不到 AI 工具寫入紀錄 → 研判是 Cursor 重啟還原分頁／工作副本時以 UTF-8 存回。
- **編碼**：NPC＝Big5／CP950＋CRLF（AI 編輯工具會存成 UTF-8，改完必驗）；`.bat` 純 ASCII；`安全編譯.ps1` 等含中文 `.ps1` 要 UTF-8 BOM。詳見 `.cursor/rules/encoding-and-file-ops.mdc`
- **資料庫**：測服連 `127.0.0.1:3308`、正式連 `127.0.0.1:3306`，庫名都叫 `ragnarok` 但是分開的資料庫（2026-11-03 更正，不是共用）；預設只 SELECT，正式庫寫入須主人同意；帳密與玩家密碼不可寫入檔案／輸出。**查數據（分析／統計／picklog 等）須先有當天備份，從備份查，禁止對正式 3306 跑重查詢以免 LAG／斷線**（例外：主人明確要即時查，或極輕量單表 SELECT）。詳見 `.cursor/rules/database-safety.mdc`、`.cursor/rules/query-from-backup.mdc`
- **RODEX 寄信**：補償／GM 寄信**禁止**直接 `INSERT` `mail`／`mail_attachments`（在線無新信通知）；**必須**走腳本 `mail`。詳見 `.cursor/rules/rodex-mail-notify.mdc`

- **GM 禁止產生 P點**：新增「間接給 P點」的道具要加進 `atcommand_nocash_itemlist[]` 並重編。詳見 `.cursor/rules/gm-no-cash.mdc`
- **GM 員工帳交易監控**：`<REDACTED_ACCOUNT>`（<REDACTED_ID>）、`<REDACTED_ACCOUNT>`（<REDACTED_ID>）、`<REDACTED_ACCOUNT>`～`<REDACTED_ACCOUNT>`（<REDACTED_ID>～<REDACTED_ID>）之外流（交易／郵寄／丟地／擺攤）須留意回報；詳見 `GM員工帳號監控.md`、`.cursor/rules/gm-staff-trade-watch.mdc`
- **BOSS／MVP 血量**：強度依照 rAthena 最新版本（官方怪用 `db/re/mob_db.yml` 原值）；`mob_db_boss_mvp_scale.yml` 自 12-03 起**未載入、維持不載**；不要重跑 `tools/gen_boss_mvp_scale.py`、`mvp_hp_rate` 維持 100；副本王加強用 `F_FR_BossScale`（`npc/custom/怪物強度縮放.txt`）。詳見 `.cursor/rules/boss-mvp-hp.mdc`
- **Discord 閒聊茶廳只發更新內容與公告**（維護／開服／改版說明）。複製警報、掉寶、內部巡檢**不要**發到 `💬◟閒聊茶廳`（`1533617279789568110`）；掉寶走 `🎉掉寶公告🎉`，複製巡檢走 `🎫管理專用🎫`。詳見 `.cursor/rules/discord-chat-policy.mdc`
- 問主人時用一般文字列出問題（主人偏好純文字，不用選單表單）

---

## 一、文件維護規則（最重要）

### 動作記錄
- **所有動作都要記錄**：除了 AI 自己做的調查以外，所有調查、修改、新增、刪除都要記錄到 `record.md`
- **程式編譯必記 MD5 與標明「待上線」**：新程式編譯後，務必附上 MD5、修改項目與實測結果，並註明「待上線」（或「待維護上線（YYYY-MM-DD 18:00）」）；未記錄者維護時不自動上線
- **即時更新**：每完成一個動作就立即更新記錄，不要累積
- **格式一致**：使用 `| 時間 | 動作 | 目標 | 說明 |` 的表格格式
- **編譯後必加「待上線」**：新 exe 的 MD5＋改了什麼＋測好沒有；沒這行 18:00 不自動換正式程式（見 `prod-exe-pending.mdc`）

### 文件同步
- 修改任何功能後，必須檢查相關的 .md 文件是否需要同步更新
- 相關文件清單：
  - `record.md`：所有修改記錄
  - **`自創.md`：本服自創／自訂內容總冊（道具 ID＋名稱等；新增必寫）**
  - **`自創技能.md`：自創技能完整做法（服務端／客戶端／特效／狀態列／發布）**；Cursor skill：`.cursor/skills/custom-skill/`；rule：`.cursor/rules/custom-skill.mdc`
  - `VIP系統.md`：VIP 系統完整資訊
  - `新增道具.md`：道具新增/修改指南
  - `自動練功系統.md`：自動練功系統技術文件
  - `專案導覽.md`：專案概述
  - **`NPC語法.md`：NPC／腳本語法手冊（變數、常用指令參數、Pandas 專用、常見坑；寫腳本必讀）**
  - **`客戶端更新.md`：增量發布／禁止整包重灌 patch**
  - **`ROTP文件站.md`：ROTPDocs 本服筆記（official_data／官方外觀）；skill `rotp-docs`**
  - **`更新教學.md`：桌面／網頁更新一步步教學**（教學 F＝公開站重打 `Online.js`）
  - **`ROWEB/公開站單檔與更新.md`：公開站跟原本差在哪、三條更新路**
  - **`開服與客戶端更新.md`：開服與雙端更新總覽**
  - `GM指令清單.md`：GM 指令說明
  - `服飾系統.md`／`服飾.md`：Costume 服飾現況與可用清單
  - `規則.md`：修改規範（含「自創技能」摘要）
- 如果文件內容與現況不符，必須修正
- **凡新增／修改／刪除自創道具或其他自訂內容：同步更新 `自創.md`（清單＋變更紀錄）**
- **凡新增／修改自創技能：同步更新 `自創技能.md`／`自創.md`（必要時 `套裝.md`）**

### 文件格式
- 使用繁體中文
- 表格用 Markdown 格式
- 檔案路徑用反引號包裹（如 `npc/custom/vip_autofarm.txt`）
- 程式碼用 code block 包裹

---

## 二、代碼修改規則

### 腳本繁體化規則（重要！）
- **只翻譯對話和選項**：只修改 `mes "..."`、`select("...")`、`dispbottom "..."`、`waitingroom "..."` 裡的文字
- **禁止翻譯函數名稱**：如 `Chk`、`GetTierCount`、`GetMonsterName` 等自訂函數名保持原樣
- **禁止翻譯變數名稱**：如 `Mission0`、`#Mission_Count`、`.@tier` 等變數保持原樣
- **禁止翻譯腳本指令**：如 `mes`、`next`、`select`、`setd`、`getd`、`callfunc` 等保持原樣
- **禁止翻譯陣列名稱**：如 `.lv1`、`.Reward`、`.cp_reward` 等保持原樣
- **禁止翻譯標籤名稱**：如 `Mission_Status:`、`Monster_List:`、`OnInit:` 等保持原樣
- **顏色代碼保留**：如 `^1A66FF`、`^000000`、`^FF0000` 等顏色代碼不動
- **註解可選翻譯**：`//` 註解可翻譯成中文，但不影響功能
- **NPC 名稱可翻譯**：`script` 指令後的 NPC 顯示名稱可翻譯

### 優先打補釘修復
- 盡量以打補釘修復的方式修改代碼
- 除非重寫整段代碼明顯比修復或打補釘方式好
- 如果需要重寫，必須先告訴用戶原因，讓他們決定

### 刪除代碼規則
- **禁止隨意刪除代碼**：偵測到需要刪除代碼時，必須先經過用戶同意
- **簡單解釋**：用3歲小孩也能聽懂的方式解釋為什麼需要刪除
- **影響確認**：刪除前要確認不會影響其他功能

### 小段修改規則
- **小段修改**：代碼盡量小段修改，避免一次改太多
- **延伸檢查**：有修改的地方要檢查延伸到底的代碼
- **前後比對**：確保修改前後的代碼是正確的
- **相容性檢查**：函數、參數都要是相容的，不能破壞原有功能

---

## 三、檔案管理規則

### 禁止隨意刪除檔案
- **刪除前必須同意**：任何檔案刪除前必須經過用戶同意
- **代碼修正為主**：優先修正代碼，除非無法優化必須整段重作
- **重作需說明**：如果需要整段重作，必須用三歲小孩都能懂的方式解釋原因
- **等待同意**：解釋後必須等待用戶同意才能進行

### 測試與調試檔案管理
- **自動刪除**：所有測試、調試代碼使用完畢後自動刪除
- **包含類型**：測試腳本、測試輸出、調試日誌等暫時性檔案
- **保留原則**：僅保留正式的配置檔案

---

## 四、客戶端檔案修改規則（重要！）

### iteminfo_sak.lub 修改
- **禁止用 Python big5 編碼修改**：會破壞 EUC-KR 資源名稱 bytes
- **必須用 PowerShell Latin1 模式**：用 `ISO-8859-1` 編碼 1:1 保留所有 bytes
- **修改前必須備份**
- **搜尋 identifiedDescriptionName 時用 `, identifiedDescriptionName`** 避免誤匹配 `unidentifiedDescriptionName`
- 詳細做法見 `新增道具.md`「修改 iteminfo_sak.lub 的安全方式」章節
- 自創背包／掉落圖必須寫入三套資料夾名（韓文、桌面 CP950、網頁 Latin-1），見 `新增道具.md`「自創圖示三套資料夾名」

### item_db.yml BOM 注意事項
- 開頭必須是單一 BOM（`EF BB BF`）或無 BOM
- 雙重 BOM 會導致 YAML 解析失敗，所有自訂道具消失
- 避免用 PowerShell `Copy-Item` 複製 yml 檔案，改用 `[System.IO.File]::ReadAllBytes` + `WriteAllBytes`

---

## 五、執行效率規則

### 並行使用 subagent
- **最大化速度**：盡量使用 subagent 並行完成任務
- **獨立任務拆分**：把可獨立的工作拆成多個 subagent 同時跑
- **避免序列化**：不要一個一個慢慢做，能同時做的就同時做
- **探索 vs 實作**：探索類任務用 subagent_explore，實作類用 subagent_general

### 效能目標
- 以 **800 人同時在線**為效能預設目標
- 避免在高頻操作（如道具使用、戰鬥）中查詢 SQL
- 善用臨時變數（`@`）和快取機制減少 SQL 負擔

---

## 六、Git 規則

- NEVER update git config
- NEVER use `-i` flags（interactive mode not supported）
- DO NOT push unless explicitly asked
- DO NOT commit if no changes exist
- 提交訊息用繁體中文，聚焦「為什麼」而非「做了什麼」

---

## 七、專案概覽

- **伺服器**：Pandas-1.2.4（rAthena 衍生，Renewal / `re` 模式，含三轉／四轉與 `db/re/`／`npc/re/`）
- **客戶端**：自由仙境（2025-07-16 kRO Ragexe, freero.exe）
- **編碼**：伺服器端 UTF-8，客戶端 iteminfo_sak.lub 為 Big5 + EUC-KR 混合
- **資料庫**：MySQL（xampp），帳號 ragnarok
- **完整文件清單**：見 `專案導覽.md`

---

## 八、稱號系統技術文件

### 基本架構
- **伺服器腳本**：`npc/custom/title_system.txt`（Big5 編碼）
- **客戶端定義檔**：`自由仙境\data\luafiles514\lua files\datainfo\titletable.lub`（Big5 編碼）
- **原始碼開關**：`src/config/pandas.hpp` 的 `Pandas_Character_Title_Controller`

### 稱號 ID 對照表

| ID | 稱號名 | 取得條件 | 備註 |
|----|--------|---------|------|
| 1 | 新手冒險者 | 客戶端預設 | 官方 |
| 2 | 公會領袖 | 客戶端預設 | 官方 |
| 3 | MVP 獵人 | 客戶端預設 | 官方 |
| 4 | 精鍊大師 | 客戶端預設 | 官方 |
| 5 | 百萬富翁 | 客戶端預設 | 官方 |
| 6 | PVP 王者 | 客戶端預設 | 官方 |
| 7 | 探險家 | 客戶端預設 | 官方 |
| 8 | 商城常客 | 客戶端預設 | 官方 |
| 9 | 幸運兒 | 客戶端預設 | 官方 |
| 10 | 傳說中的勇者 | 客戶端預設 | 官方 |
| 1005 | 新手探險家 | 新玩家登入自動賦予 | 自訂 |
| 1006 | 資深探險家 | 創角超過 3 天 | 自訂 |
| 1007 | 菁英冒險家 | 創角超過 7 天 | 自訂 |
| 1010 | 裂界見證者 | 《裂界紀元》第 1 章完成 | 自訂 |
| 1011 | 亡國騎士之友 | 《裂界紀元》第 2 章完成 | 自訂 |
| 1012 | 時之守護者 | 《裂界紀元》第 3 章完成 | 自訂 |
| 1013 | 流亡者 | 《裂界紀元》第 4 章完成 | 自訂 |
| 1014 | 東渡者 | 《裂界紀元》第 5 章完成 | 自訂 |
| 1015 | 太虛知情人 | 《裂界紀元》第 6 章完成 | 自訂 |
| 1016 | 真相追尋者 | 《裂界紀元》第 7 章完成 | 自訂 |
| 1017 | 生之玉簡守護者 | 《裂界紀元》第 8 章完成 | 自訂 |
| 1018 | 江湖行者 | 《裂界紀元》第 9 章完成 | 自訂 |
| 1019 | 跨界者 | 《裂界紀元》第 10 章完成 | 自訂 |
| 1020 | 末日見證者 | 《裂界紀元》第 11 章完成 | 自訂 |
| 1021 | 創世者之敵 | 《裂界紀元》第 12 章完成 | 自訂 |
| 1022 | 識之繼承者 | 《裂界紀元》第 13 章完成 | 自訂 |
| 1023 | 星學園特別生 | 《裂界紀元》第 14 章完成 | 自訂 |
| 1024 | 心之守門人 | 《裂界紀元》第 15 章完成 | 自訂 |
| 1025 | 時代旅人 | 《裂界紀元》第 16 章完成 | 自訂 |
| 1026 | 源庭訪客 | 《裂界紀元》第 17 章完成 | 自訂 |
| 1027 | 斬影者 | 《裂界紀元》第 18 章完成 | 自訂 |
| 1028 | 裂痕修復者 | 《裂界紀元》第 19 章完成 | 自訂 |
| 1029 | 現世回歸者 | 《裂界紀元》第 20 章完成 | 自訂 |
| 1030 | 源之繼承者 | 《裂界紀元》第 21 章完成 | 自訂 |
| 1031 | 六柱盟主 | 《裂界紀元》第 22 章完成 | 自訂 |
| 1032 | 踏淵者 | 《裂界紀元》第 23 章完成 | 自訂 |
| 1033 | 羈絆裁定者 | 《裂界紀元》第 24 章完成 | 自訂 |
| 1034 | 裂界紀元終結者 | 《裂界紀元》第 25 章完成 | 自訂 |
| 1050 | 圖鑑學徒 | 怪物圖鑑完成度 25%（`npc/custom/怪物圖鑑.txt`，gainchartitle；隱藏成就 51050） | 自訂 |
| 1051 | 圖鑑研究員 | 怪物圖鑑完成度 50%（`npc/custom/怪物圖鑑.txt`，gainchartitle；隱藏成就 51051） | 自訂 |
| 1052 | 圖鑑博士 | 怪物圖鑑完成度 75%（`npc/custom/怪物圖鑑.txt`，gainchartitle；隱藏成就 51052） | 自訂 |
| 1053 | 萬物圖鑑大師 | 怪物圖鑑完成度 100%（`npc/custom/怪物圖鑑.txt`，gainchartitle；隱藏成就 51053） | 自訂 |
| 1054 | MVP 獵殺者 | 怪物圖鑑全部 MVP 登錄（`npc/custom/怪物圖鑑.txt`，gainchartitle；隱藏成就 51054） | 自訂 |
| 1070 | 霜瀾過客 | 《霜瀾江湖錄》第 1 章完成（`setchartitle`；隱藏成就 51070） | 自訂 |
| 1071 | 測砂學徒 | 《霜瀾江湖錄》第 3 章完成（成就 51071） | 自訂 |
| 1072 | 邊書行走 | 《霜瀾江湖錄》第 6 章完成（成就 51072） | 自訂 |
| 1073 | 夜巷同行 | 《霜瀾江湖錄》第 8 章完成（成就 51073） | 自訂 |
| 1074 | 霜瀾完錄者 | 《霜瀾江湖錄》第 10 章完成（成就 51074） | 自訂 |

### 伺服器端指令
- `setchartitle <稱號ID>{,<角色編號>}`：設定玩家**當前顯示**的稱號；`title_id>0` 時同時寫入擁有清單
- `getchartitle {<角色編號>}`：取得玩家當前顯示的稱號 ID（0 = 無稱號）
- `haschartitle <稱號ID>{,<角色編號>}`：是否已**擁有**該稱號（查 `sd->titles`）
- `gainchartitle <稱號ID>{,<角色編號>}`：只授予擁有權（不改變頭上顯示）
- `@title <稱號ID>`：GM 指令，手動設定顯示稱號（0 = 取消顯示；>0 亦寫入擁有清單）

### 伺服器端資料結構
- `sd->titles`：玩家**擁有**的所有稱號清單（可多個；裝備欄切換驗證用）
- `sd->status.title_id`：玩家**當前顯示**的稱號（只有一個）
- `char.title_id`：目前顯示稱號（持久化）
- `char_title` 表（`char_id` + `title_id` PK）：**已擁有**稱號清單（見 `sql-files/char_title.sql`）
- 登入時在成就標題載入後合併 `char_title`；若 `title_id>0` 但不在表內會自動補登（舊角色遷移）

### 裝備欄與隱藏成就
- 客戶端裝備欄清單仍依「已完成且有 TitleId 的成就」
- 自訂稱號對應隱藏成就：`db/import/achievement_db.yml`，成就 ID = `50000 + TitleId`（例 `51005`→`1005`）
- `setchartitle`／`gainchartitle` 會完成並標記 rewarded，再 `clif_achievement_list_all`
- 備援：隨身管家「稱號簿」（`title_book_menu`）可列出 `char_title` 並切換／取消顯示

### 客戶端 titletable.lub 格式
```lua
title_tbl = {
    [1] = "新手冒險者",
    [1005] = "新手探險家",
    -- ...
}
GetTitleString = function(titleID)
    if title_tbl[titleID] ~= nil then
        return title_tbl[titleID]
    end
    return ""
end
```

### 修改 titletable.lub 注意事項
- **編碼為 Big5**：修改時必須用 Big5 編碼寫入，不能用 UTF-8
- **修改前必須備份**：`.bak` 檔案備份
- **修改後需重啟客戶端**：不是只重啟伺服器
- **GRF 內的 titletable.lub 不需改**：自由仙境 data 資料夾優先於 GRF

### 稱號效果實作方式（未來擴充用）
若要讓稱號帶有特殊效果，有兩種方向：

**方式一：只看當前裝備的稱號（不累積）**
- 用 `getchartitle()` 檢查當前顯示的稱號 ID
- 玩家切換稱號 → 效果跟著切換
- 同時間只有一個稱號的效果生效

**方式二：擁有就有效果（會累積）**
- 檢查稱號是否在玩家的 `sd->titles` 清單裡
- 所有獲得過的稱號效果都疊加
- 需要修改原始碼或用 NPC 過濾器實作

### 封包版本需求
- 客戶端封包版本必須 >= `20150513` 才能使用稱號系統
- 目前伺服器 PACKETVER = `20250716`（符合需求）

### 相關原始碼位置
- `src/map/pc.cpp`：`pc_title_gain` / `pc_title_load` / `pc_title_has`
- `src/map/script.cpp`：`setchartitle` / `getchartitle` / `haschartitle` / `gainchartitle`
- `src/map/npc.cpp`：`npc_change_title_event`（腳本／GM 授予時寫入擁有）
- `src/map/clif.cpp`：`clif_parse_change_title` 封包處理
- `src/config/pandas.hpp`：`Pandas_Character_Title_Controller` 及腳本指令開關
- NPC：`npc/custom/title_system.txt`、`npc/custom/vip_autofarm.txt`（稱號簿）

---

## 九、簽到系統技術文件

### 基本架構
- **功能開關**：`conf/battle/feature.conf` 的 `feature.attendance`（**目前 on**）
- **活動設定檔**：`db/import/attendance.yml`（目前：**20261101～20261130**，期間內任選 20 天，每天 **39252 打卡轉蛋 ×1**；改期以 yml 為準，並同步客戶端 `CheckAttendance.lub`）
- **主設定檔**：`db/attendance.yml`（import pre-re 和 import 版本）
- **客戶端 UI**：`自由仙境\System\CheckAttendance.lub`（**須與 `attendance.yml` 獎勵／日期一致**；顯示用。網頁走 `/webdata/`）
- **原始碼**：`src/map/pc.cpp` 的 `AttendanceDatabase`（行 104-279）
- **自訂道具**：`39252` 打卡轉蛋（2026-10 期每日獎勵；32 種獎池見 `自創.md`）；`39080` 服飾抽獎券（轉蛋獎項之一；兌換 NPC 另做）
- 上期（2026-08-25～09-24）第 20 天限定服飾 `19507` (服飾)燦爛太陽，本期無

> 網頁／客戶端格子圖示來自 `CheckAttendance.lub` 的 `Reward` 表；伺服器發獎來自 `attendance.yml`。兩邊不同步時會「能領但看不見／圖示錯」。

### 玩家權限
- `conf/groups.yml` 中一般玩家群組（Id: 0）已設定 `attendance: true`
- 沒有此權限的群組會看到「You are not allowed to use the attendance system.」

### 活動設定格式（db/import/attendance.yml）
```yaml
Header:
  Type: ATTENDANCE_DB
  Version: 1

Body:
  - Start: 20260813        # 開始日期 (YYYYMMDD)
    End: 20260913          # 結束日期 (YYYYMMDD)
    Rewards:
      - Day: 1             # 第1天
        ItemId: 501        # 道具 ID
        Amount: 10         # 數量
      - Day: 2
        ItemId: 502
        Amount: 5
      # ... 每天都要定義，不能跳過
```

### 獎勵發送機制
- 獎勵透過**郵件(RODEX)**發送，不是直接放入背包
- 每天限領一次，系統用 `ATTENDANCE_DATE_VAR` 記錄最後簽到日期
- 用 `ATTENDANCE_COUNT_VAR` 記錄累計簽到天數
- 郵件標題/內容用 msg 788-790（`conf/msg_conf/map_msg.conf`）

### 日期規則
- 日期格式：`YYYYMMDD`（例如 20260813 = 2026年8月13日）
- 活動期間不能重疊（伺服器會檢查碰撞）
- 過期的活動（End < 今天）會被自動跳過

### GM 指令
- `@reloadattendancedb`：重新載入簽到資料庫（修改 attendance.yml 後使用）

### 相關原始碼位置
- `src/map/pc.cpp`：`AttendanceDatabase::parseBodyNode`（行 113-279）
- `src/map/pc.cpp`：`pc_attendance_period`（行 16484-16496）
- `src/map/pc.cpp`：`pc_attendance_enabled`（行 16498-16506）
- `src/map/pc.cpp`：`pc_attendance_rewarded_today`（行 16508-16510）
- `src/map/pc.cpp`：`pc_attendance_counter`（行 16512-16532）
- `src/map/pc.cpp`：`pc_attendance_claim_reward`（行 16534-16590）

### 目前狀態
- **打卡轉蛋簽到進行中**（yml 現行期）：測服＋正式 `feature.attendance: on`；客戶端 `EvendOnOff = 1`
- 活動期：`db/import/attendance.yml` Start **20261101**／End **20261130**；Day 1–20 皆 `39252` ×1（介面固定 20 格＝每人最多領 20 天，期間內漏簽仍可補滿）；換期後須 `@reloadattendancedb`＋客戶端日期對齊
- 客戶端 `CheckAttendance.lub`／`CheckAttendance_sak.lub`：`StartDate`／`EndDate` 與 yml **一致**（避免 UI／伺服器不一致）
- 玩家權限 `groups.yml` 仍為 `attendance: true`
- 生效：雙端 `@reloadbattleconf`＋`@reloadattendancedb`（或重開 map）；玩家跑更新器（桌面 version／webdata version 見 `record.md`）後重開 freero／清網頁 IndexedDB
- 獎勵經 **RODEX 郵件**發送；服飾抽獎券兌換 NPC 尚未實作
- **再開下期活動時**：改 `attendance.yml` 的 Start／End（與客戶端日期對齊）＋雙端發布＋`@reloadattendancedb`

## 🔴 正式服 picklog / zenylog 查詢禁令（2026-11-19，map 卡死根因）
- picklog（約 3800 萬筆、1.7GB）、zenylog（約 1260 萬筆）是 **MyISAM、只有 id 和 type 索引**。任何會掃全表的查詢（`WHERE nameid=…`、`WHERE char_id=…`、`ORDER BY id DESC LIMIT n` 但條件很稀有、`COUNT(*) WHERE type=…`、`WHERE type='$'` 匯出）會鎖表數分鐘，map-server 主執行緒寫 picklog 時會被卡住 → **全服卡死**（11/17 22:54、11/19 22:35 兩次都是這樣，dump 堆疊為 log_pick → SqlStmt_Execute → recv）。
- 只准用 **id 範圍切片**：`WHERE id>=X AND id<X+20000 AND …`（每片 ≤20000 筆、片間 sleep），先用 `ORDER BY id DESC LIMIT 1` 取最大 id。或先把需要的區段複製到測試庫再查。
- 不准在正式庫對這兩張表做 ALTER / ADD INDEX / OPTIMIZE / 匯出全表（需老闆核准並在維護時做）。