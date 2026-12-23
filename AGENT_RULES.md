# AGENT_RULES — 給所有 AI／Agent 的簡明規則與進度（2026-10-31 整理；2026-11-07 多 AI 單一真相）

> **所有 AI（Cursor／Devin／Arena／Grok／AGY／Windsurf…）動手前先讀本檔 → `AGENTS.md`（詳細規則）→ 任務相關的 `.cursor/skills/*/SKILL.md` 與專題 `.md`；改完必查 `record.md`。**
> 本檔**不得寫入任何密碼、Token、金鑰**。需要時請向老闆要，或讀環境設定，但不要印出、不要寫進檔案。
> 用繁體中文、簡短白話回覆老闆；不確定就問，不要猜。

## 零、多 AI 規則：單一真相來源（必守）

### 白話：總規則只有一份，在 git 根目錄

- **權威只有這兩個檔**（都在 `C:\Users\adi\Desktop\Pandas-1.2.4\`，也就是本 repo 根目錄）：
  - `AGENT_RULES.md`（簡明、先讀）
  - `AGENTS.md`（完整規則）
- **不要在** `.cursor/`、`.devin/`、或各 AI 自己建的資料夾裡**再放第二份 `AGENTS.md`**。那些目錄只放「專題規則檔」（`.mdc`／鏡像 `.md`）和 **skill**，是附錄／鏡像／暫存，**不是**另一個總規則入口。
- **老闆叫 AI 做事時，最穩的開場白**（建議逐字用絕對路徑）：
  - 「先讀 `C:\Users\adi\Desktop\Pandas-1.2.4\AGENT_RULES.md`，再讀同目錄的 `AGENTS.md`，再動手。」
- 若工作區只開成 `自由仙境`、`ROWEB`、`開服` 等**子資料夾**、沒把 **Pandas 根**加進工作區，很多工具**不會自動看到**根目錄的 `AGENTS.md`——這不是「各 AI 各讀各資料夾的 AGENTS」，而是**根本沒開到那份檔所在的路徑**。

### 各工具實際會怎麼讀（誠實說明）

| 工具 | 實際行為 | 老闆要怎麼叫才穩 |
|------|----------|------------------|
| **Cursor** | 工作區含 Pandas 根時，常會把根目錄 `AGENTS.md` 當 always-on；**自動、持續套用的是** `.cursor/rules/*.mdc`（不是「只讀 .cursor 裡的 AGENTS」——`.cursor` 裡也**不該**有 AGENTS）。Skills 讀 `.cursor/skills/`。 | 工作區加入 `Pandas-1.2.4` 根；或下指令帶上兩個 MD 的絕對路徑。 |
| **Devin** | 讀 **repo 根**的 `AGENTS.md` ＋本檔 `AGENT_RULES.md`（若在 repo 內）＋ **`.devin/rules`**（鏡像）與 **`.devin/skills`**。**.devin 裡沒有、也不該有獨立的 AGENTS 總則。** | Clone／開在 Pandas repo 根；規則變更 push 後 Devin 才吃到新版。 |
| **Arena** | **只看 GitHub** 上這個 repo **根目錄**的檔（push 之後）。不讀本機 `C:\…`。 | 改完 `AGENT_RULES`／`AGENTS` **務必 push `main`**；請它先看根目錄 `AGENT_RULES.md`。 |
| **Grok／AGY 等** | **沒有**跟 Cursor 一樣的自動綁定；通常要老闆**指定檔案路徑**、@ 檔案、或貼進對話。工作區若沒開 Pandas 根，就不會讀到根 `AGENTS.md`。 | 用上面「最穩開場白」的**絕對路徑**；或先把兩個 MD 內容貼給它。 |

**權威順序**（內容衝突時由上往下為準）：

1. 本檔 `AGENT_RULES.md`（簡明、路徑、老闆必守）
2. `AGENTS.md`（完整規則與稱號／簽到等技術文件）
3. `.cursor/rules/*.mdc`（專題規則；Cursor 自動套用）
4. `.cursor/skills/*/SKILL.md`（操作步驟）

**規則／skill 放哪（禁止第三套）**

| 內容 | 權威位置 | 鏡像（僅 Devin） |
|------|----------|------------------|
| 總規則簡明版 | `AGENT_RULES.md` | — |
| 總規則完整版 | `AGENTS.md` | — |
| 專題規則 | `.cursor/rules/*.mdc` | `.devin/rules/*.md`（由 Cursor 同步，勿手寫兩套） |
| 操作 skill | `.cursor/skills/*/SKILL.md` | `.devin/skills/*/SKILL.md` |
| **ROWEB**（獨立資料夾、非本 repo） | `C:\Users\adi\Desktop\ROWEB\.cursor\rules\` | 無 git 鏡像；改 ROWEB 只動該目錄 |
| **不要**當規範 | `agent-tools/`、`_agent_work/`、桌面零散 prompt | 勿把任務暫存當成 repo 規則 |

**維護**：規則有變先改 **`.cursor`**（與根目錄 MD），再同步 `.devin`（等同內容）；**`.devin` 不是第二套真相**。NPC 規則（2026-11-28）：主力 **`npc-script.mdc`**＋**`npc-script-syntax.mdc`**；`npc-scripts`／`npc-script-encoding` 僅 stub 指向主檔。

## 一、路徑與環境

| 項目 | 路徑／說明 |
|---|---|
| 正式服（live） | `C:\Users\adi\Desktop\開服`（沒有 src；可有簡易 `record.md`，**功能改動仍回測服 Pandas 再同步**） |
| 測試服 | `C:\Users\adi\Desktop\Pandas-1.2.4`（也是 git 工作樹；`record.md`、`AGENTS.md`、本檔都在這） |
| 正式客戶端 | `C:\Users\adi\Desktop\自由仙境`（不要亂動；發布走既有流程，見 `客戶端更新.md`） |
| 黑暗祭司圖檔（已放棄新職業） | `Pandas-1.2.4\dark_priest_pilot\`（`frames_new` 132 張＋`keep\dark_priest_male.spr`）。測試客戶端資料夾已刪。 |
| Git | https://github.com/WXYZ0214/ro ，分支 `main`（測試服資料夾即工作樹） |
| 伺服器主機 | machineId `e47d278c-8fb0-4ceb-bb25-1f085f9125ce`（Windows、PowerShell） |
| ARENA | https://arena.ai/agent ，**只能讀 GitHub**（讀不到本機）；要給它東西必須先 push 到 GitHub；本次分支 `arena/8ab28863-ro` |

PowerShell 注意：沒有 `rg`，用 `Select-String`；Python 寫成 `.py` 檔再執行；含反引號的 SQL 用單引號包起來。

## 二、正式服程序（絕對不可殺）

- 登入 login 13572、角色 char 7852、地圖 map 5776、網頁 web 23340（PID 會因重啟而改變，**動手前先用 `Get-CimInstance Win32_Process` 確認哪些是 `開服` 路徑的程序，再避開**）。
- 測試服也有同名 exe（login/char/map/web-server.exe），**判斷路徑再動，不可用名稱批次 kill**（例如不可 `Stop-Process -Name map-server`）。
- 正式服 login 6900、測試服 login 6901。

## 三、測試服重啟方式（不要加額外參數）

每個程序一個視窗，標題 `FreeRO-TEST-<x>`：

```
cmd /k title FreeRO-TEST-<x> && cd /d C:\Users\adi\Desktop\Pandas-1.2.4 && <exe>
```

`<x>`／`<exe>` 例：`login` / `login-server.exe`、`char` / `char-server.exe`、`map` / `map-server.exe`、`web` / `web-server.exe`。重啟前先確認要關的是測試樹的 PID。

## 四、老闆的規則（必守）

1. **絕不影響正式服（live）**：不殺程序、不重啟、不重載整個腳本。
2. **改正式服前先問老闆並得到同意**；不確定是測服還是正式服，先問。
3. **先改測試樹**（Pandas-1.2.4），驗證沒問題再同步到正式服。
4. **NPC 腳本（`npc/**/*.txt`）一律 Big5（CP950）＋CRLF**：禁止用 UTF-8 工具讀回再寫；只能用位元組方式改，改完驗證（無 BOM、無 FFFD、無單獨 LF，可跑 `python tools\check_npc_encoding.py <檔>`）。
5. **每次修改前先備份**（`.bak_YYYYMMDD_說明`），**改完在 `record.md` 記錄**（時間、改了什麼、備份、驗證、有無動正式服）。
6. **不可印出或寫入** Discord token、資料庫密碼、test_mysql 密碼、APK keystore 密碼等任何機密；包含輸出、log、md、commit。
7. **不可整檔覆蓋 `開服\npc\scripts_custom.conf`**，只能逐行編輯。
8. **公告**：先擬好文字給老闆確認，核准後**逐字原文**發出，不可擅自改字。
9. **不要碰「四轉企劃」**。
10. **18:00 維護例行工作目前暫停**（不要自行啟動）。
11. **查正式資料庫要慢**：用 id 範圍＋`LIMIT`、每次查詢之間暫停、**禁止全表掃描**。預設只 SELECT，寫入須老闆同意。
12. **Autochess／自走棋：測服 2026-11-14 已停用載入**（`scripts_custom.conf` 註解、`instance_db` Id13 FreeAutoChess 註解；腳本檔保留）。正式服原本即未載入。
13. **改玩家資料庫資料列前，該玩家必須離線**；要踢人必須先公告再踢。
14. **只有老闆明確說「編譯」才編譯**（一律 `安全編譯.ps1`，低優先權，不吃滿 CPU；不可直接叫 MSBuild）。
15. **正式服程式（exe）上線順序**：編譯 → 公告 → 換檔 → **立即重啟**。編譯後要在 `record.md` 記：改了什麼、新 exe MD5、測試狀況、「待上線」。
16. **正式服熱重載**：只能用主控台逐項 `@reloadnpcfile`／`@loadnpc`／`@reloadskilldb`／`@reloaditemdb`（`python tools\console_reload.py <map_port> "admin:@..." out 4`），**禁止全域 `@reloadscript`**（會重置綿綿島、副本、道館、活動計時器）。
17. **測試服與正式服是兩個分開的資料庫（2026-11-03 更正）**：測服連 `127.0.0.1:3308`、正式服（開服）連 `127.0.0.1:3306`，庫名都叫 `ragnarok`，但是不同的 MySQL 實例，測服寫入不會影響正式玩家（測服內容是正式資料的複本）。仍預設只 SELECT；正式庫（3306）寫入須主人同意。
18. Discord 閒聊茶廳只發更新內容與公告；複製警報、內部巡檢不要發到那裡（見 `AGENTS.md`）。
19. 不確定就先問老闆；問題用一般文字列出，不用選單表單。

## 五、黑暗祭司（已放棄新職業，2026-11-01）

- 主人已下令放棄自訂職業。測服 `src`／`db`／NPC 已還原，**不再有 `JOB_DARK_PRIEST=4317`**。
- **只留圖檔**：`dark_priest_pilot\`（132 張 PNG＋`keep\dark_priest_male.spr`）。官方怪物／卡片 `DARK_PRIEST`（mob 1198 等）是原版，不要刪。
- 測試客戶端 `自由仙境_黑暗祭司測試`、`自由仙境_kRO_CustomJobs測試` 已刪。正式 `自由仙境\freero.exe` 仍是原版 MD5 `E32F5D85…`。
- 測服目前 exe 仍是 2026-10-31 那版（還認得 4317）。要乾淨程式須主人再說「編譯」。**不要**把那版待上線 exe 換到正式服。

## 六、今日（2026-10-31）重點變更索引（細節都在 `record.md`）

- 登入畫面伺服器名稱後加 `(N人)`：`src\login\loginclif.cpp`，只在測試服（待老闆驗證，再核准才上正式服；上正式需重啟 login）。
- 還原測試服 `攻城掠地.txt`（被存成 UTF-8 亂碼，已用正式服 Big5 版還原）。
- 測試版同步 GitHub（`main`）；黑暗祭司試點素材曾推到分支 `dark-priest-pilot`（圖檔）。
- 2026-11-01：放棄黑暗祭司新職業，只留圖檔；正式客戶端登入清單／多餘 IMF 已還原。
- 補齊 pre-re 缺少的技能 Status：125 招（含十六夜 3022 與影狼／朧 14 招），`db/import/skill_db.yml`，測服＋正式服皆已 `@reloadskilldb`；213 招無法補（舊版無對應狀態或本服無此技能），清單 `_status_add_list.txt`。
- 怪物圖鑑獎勵：道館轉蛋 39084 → 寶物轉蛋 39121（`npc/custom/怪物圖鑑.txt`），測服＋正式服。
- （已過時）測試客戶端 `DATA.INI`／`custom_sets_look_dp.grf` 實驗已全部刪除。

## 七、目前未完成事項（Current open items）

1. 登入畫面線上人數 `(N人)` 等老闆在測試服驗證，再決定是否上正式服。
2. 測服 exe 仍含已放棄的黑暗祭司職業；要乾淨程式等老闆說「編譯」（那版 10-31 待上線 exe **不要**自動上正式服）。
3. `vip_autofarm` 技能選單：選到技能編號 0 時要提示並退回，不要存進技能格（先改測試服）。
4. 正式服關服／重載腳本時的 `delete_timer` 動態 NPC 計時器錯誤訊息（沒有影響，下次維護處理）。
5. 攻城結束時兩座城堡缺 `OnAgitEnd2` 標籤，會跳錯誤訊息。
6. 角色 **2000046** 天賦槽有資料但沒套用。
7. 信件寄給已刪除角色（**2000574**、**2000579**）需清理。
8. 資料庫密碼曾出現在 git 歷史，考慮更換（**不要把密碼貼出來**）。
9. 更早的待辦：綿綿島肉鴿多餘 NPC 傳送點、Land Protector、autochess `fill_sec` 180、RemoteClient 8.3、APK 連結等（見 `record.md`）。

## 八、相關文件

- `AGENTS.md`：詳細規則（編碼、編譯、熱重載、客戶端瘦身、VIP 新制、Discord 規範等）
- `record.md`：所有修改紀錄（新的條目加在檔尾，格式 `| 時間 | 動作 | 目標 | 說明 |`）
- `規則.md`、`專案導覽.md`、`NPC語法.md`、`客戶端更新.md`、`自創.md`、`自創技能.md`
## 🔴 正式服 picklog / zenylog 查詢禁令（2026-11-19，map 卡死根因）
- picklog（約 3800 萬筆、1.7GB）、zenylog（約 1260 萬筆）是 **MyISAM、只有 id 和 type 索引**。任何會掃全表的查詢（`WHERE nameid=…`、`WHERE char_id=…`、`ORDER BY id DESC LIMIT n` 但條件很稀有、`COUNT(*) WHERE type=…`、`WHERE type='$'` 匯出）會鎖表數分鐘，map-server 主執行緒寫 picklog 時會被卡住 → **全服卡死**（11/17 22:54、11/19 22:35 兩次都是這樣，dump 堆疊為 log_pick → SqlStmt_Execute → recv）。
- 只准用 **id 範圍切片**：`WHERE id>=X AND id<X+20000 AND …`（每片 ≤20000 筆、片間 sleep），先用 `ORDER BY id DESC LIMIT 1` 取最大 id。或先把需要的區段複製到測試庫再查。
- 不准在正式庫對這兩張表做 ALTER / ADD INDEX / OPTIMIZE / 匯出全表（需老闆核准並在維護時做）。