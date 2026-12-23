# FreeRO_UI：天賦頁與小遊戲規劃（只規劃，未實作）
建立：2026-10-21（台北時間）。依使用者指示「有空才做」，目前沒有改任何程式、沒有編譯。

## 一、現況（查到的事實）
### 天賦網頁 C:\xampp\htdocs\talent\
- 檔案：index.php、api.php、lib.php（.htaccess 禁止直接存取 lib.php）、talent.js（約 60KB）、talent.css、talent_nodes.json、talent_skills.json。
- 身分驗證：遊戲內 `@talent`（npc\custom\天賦系統.txt，TalentCore／F_TalentWebLink）產生一次性 token：md5(隨機)，寫入 `talent_token`（account_id、char_id、char_name、expire、used），每角色 10 秒冷卻，有效期 `.token_ttl`。玩家開 `http://freero.duckdns.org/talent/?t=<token>`。
- index.php 呼叫 talent_consume_token()：`UPDATE talent_token SET used=1 WHERE token=? AND used=0 AND expire>=?` → 建立 session（cookie TALENTSID，閒置 1800 秒），之後只信任 session 內的 char_id，前端不帶 char_id。
- api.php：`?action=state`（GET）；learn、reset、slot_pick、slot_up（POST，加 X-Talent-CSRF 標頭）。
- 資料表：talent_points（sp、spent、reset_credit）、talent_data（node_id）、talent_skill（slot、skill_id、skill_lv）、talent_token、talent_dirty。加點在 PHP 交易中做（SELECT … FOR UPDATE），寫完 talent_mark_dirty()。
- 套用方式：網頁直接寫 DB，玩家要「重新登入」或輸入 `@talent sync` 才會在 map server 生效（NPC 提示文字就是這樣寫）。天賦是自訂資料表，不是 char 存檔欄位，所以角色在線時改 DB 不會被 char-server 存檔覆蓋；問題只在「生效時機」。
- 結論：已有可用的 JSON API，懸浮窗可以直接用，不必再做伺服器端加點邏輯。

### FreeRO_UI（tools\FreeRO_UI\main.cpp，約 123KB）
- 繪製：Win32 GDI 視窗（CreateFontW、FillRect，字型建一次重複使用），WS_EX_TOOLWINDOW，分頁 g_currentTab／kVisibleTabs（8 個分頁）。沒有 D3D、沒有 ImGui、沒有 WebView。
- 身分：DLL 啟動時用 rand_s 產生 32 位 hex token，透過遊戲聊天送出 `@autofarm ui <token>`；map server 只把資料寫到 `<afui_data_dir>/<md5(token)>.txt`（目前 C:\xampp\htdocs\api\afui_test\d\）。
- 通訊：WinHTTP GET `<http_base>/s.php?t=<token>`（預設 http://freero.duckdns.org/api/afui_test），s.php 只讀檔，不碰 DB；另有靜態檔模式。指令一律是「打字 → 遊戲聊天 → @指令」送到 map server。
- 客戶端 data 有 texture、sprite、luafiles514、imf 等資料夾（UI 貼圖在 texture\유저인터페이스 底下，是 BMP，GDI 可直接讀）。

## 二、天賦頁做法比較
| | A 原生 GDI 頁面＋現有 PHP API | B 內嵌 WebView2 開現有網頁 |
|---|---|---|
| 工作量 | 大：要在 C++ 重做節點圖、拖曳、說明（talent.js 60KB 的邏輯） | 小：開一個子視窗載入網址即可 |
| 依賴 | 無 | 需要 WebView2 Runtime（Win10 舊機可能沒有）＋ WebView2Loader.dll、SDK，DLL 體積變大，注入程序內跑 Chromium 有相容性與記憶體風險 |
| 外觀 | 可做成 RO 原生風格 | 網頁風格，除非另做 RO 風 CSS |
| 負載 | 只有點開時才打 API | 同左；每位玩家多一個瀏覽器程序（約 100MB+ 記憶體，在玩家電腦，不在伺服器） |

### 共同的身分問題（最重要）
- 現有懸浮窗 token 只用來讀檔，伺服器不知道「token → char_id」，不能拿來寫天賦。
- 建議：懸浮窗按「天賦」→ 送出遊戲內指令（新增 `@talent ui`，或讓 `@talent` 支援安靜模式），map server 照 F_TalentWebLink 產生一次性 token，但不顯示對話框，而是寫進該玩家的 afui 狀態檔（md5(token).txt 多一行 `TALENT_URL=` 或 `TALENT_TK=`）。懸浮窗 1 秒內重讀就拿到 → 用它開網頁或換 session。
- 這樣身分仍由 map server（玩家已登入的連線）保證，無法偽造別人的 char_id；token 一次性＋短效期，沿用現有機制。

### 建議（分兩步）
1. 第一步（最小改動，最快）：懸浮窗加「天賦」按鈕 → 送 `@talent ui` → 拿到網址後用 ShellExecute 開預設瀏覽器。玩家不用打指令或點對話框連結。不需要 WebView2。
2. 第二步（要「不開網頁」時）：做 A，原生 GDI 天賦頁，呼叫現有 api.php（state/learn/reset/slot_*）。DLL 內用 WinHTTP 處理 TALENTSID cookie 與 CSRF。加點後自動送 `@talent sync` 讓它立即生效，不用重新登入。
- 不建議 B：依賴重、注入環境風險高，而且得到的還是網頁外觀。

### 天賦修改清單（未來實作時）
- main.cpp：新增「天賦」分頁／按鈕；解析狀態檔的 TALENT_TK；（步驟 2）WinHTTP POST、cookie、CSRF、JSON 解析（state 回傳）、節點清單繪製、加點／重置確認框、成功後送 `@talent sync`。
- npc\custom\天賦系統.txt（Big5＋CRLF）：新增 `@talent ui` 分支：產生 token，不 mes，交給 map 寫入 afui 狀態檔（或呼叫自訂 script 指令）。
- src\map（afui 狀態檔寫入處，pc_afui_enable 相關）：支援附加 TALENT_TK 欄位（需要編譯 map-server）。或者不改 src，改用玩家變數＋現有狀態輸出欄位，要再看 afui 檔格式決定。
- talent\index.php／api.php：多一個 `?t=` 換 session 的 JSON 端點（例如 api.php?action=auth，POST token → 回 csrf），供原生頁面使用。lib.php 不用改。
- 測試先在測試樹／測試服（測試服不可連共用 ragnarok DB）。

## 三、主選單 RO 原生風格
- 可行：GDI 載入客戶端 data\texture\유저인터페이스 的 BMP（視窗底板、按鈕 btn_*、標題列），RO 慣例洋紅 #FF00FF 當透明色 → 用 TransparentBlt；做成 9 宮格拉伸成任意大小。字型用 RO 預設的系統字（細明體／新細明體 12px）就很像原生。
- 注意：貼圖要從 GRF 或 data 讀，若只在 GRF 裡要自己寫 GRF 解壓（較麻煩），建議把需要的幾張 BMP 先抽出放 data\freero_ui\，跟 patch 一起發布。
- 主選單：掛機／天賦／小遊戲（照 kVisibleTabs 的分頁機制擴充）。

## 四、小遊戲框架（本機繪製，伺服器判定）
- 原則：客戶端只負責顯示與輸入；題目／亂數種子／結果／獎勵都由伺服器決定並記錄，客戶端送來的「分數」不可信。
- 流程：開始 → 伺服器發局 id＋種子（或題目）並扣當日次數 → 玩家操作 → 送出答案／操作紀錄 → 伺服器驗證、判定、發獎（記錄 log）→ 懸浮窗顯示結果。
- 發獎方式：玩家在線時改道具 DB 會被存檔覆蓋，所以不要直接寫 inventory。建議 (a) 由 map server NPC 腳本發獎（`@minigame` 指令，結果經 afui 狀態檔回傳），或 (b) PHP 寫入 mail＋mail_attachments（之前補償信就用這方法，在線也安全）。
- 每日次數：新表 minigame_log（char_id、game、day、count、PRIMARY KEY(char_id,game,day)），每局一筆有索引查詢，800 人在線負載很低。也可以用 NPC 的 `#` 帳號變數或角色變數＋日期。
- 身分：跟天賦一樣，用 map server 發的一次性 token／session，不信任客戶端給的 char_id。

### 建議 2–3 款
1. 每日轉盤／翻牌：伺服器直接抽，客戶端只播動畫。最簡單，完全沒有作弊空間。
2. 猜大小／比大小（連續猜 N 次）：伺服器保存牌序，每猜一次送一次答案，伺服器回對錯。
3. RO 知識問答：題庫放伺服器（可用 item_db／mob_db 生題：「這張卡片是哪隻魔物掉的」），每題限時，伺服器檢查答案與作答時間。也可以跟待定的「益智問答」共用題庫。
- 不建議需要即時反應的遊戲（打地鼠、跳躍），伺服器無法驗證分數。

### 需要的端點／腳本
- 方案 NPC 版：npc\custom\minigame.txt（Big5＋CRLF）：bindatcmd `minigame start|answer`，用 `.@` 變數保存局面，結果與獎勵在腳本內判定，透過 afui 狀態檔回傳給懸浮窗。不需要 PHP 和編譯（除非 afui 狀態檔要新欄位）。
- 方案 PHP 版：htdocs\api\minigame\start.php、answer.php＋minigame_log／minigame_session 表，獎勵走 mail。
- 建議 NPC 版：沿用現有「懸浮窗打指令 → map → 狀態檔」管道，身分天生可靠，發獎安全。

## 五、待使用者決定
1. 天賦：先做「一鍵開瀏覽器」（步驟 1），還是直接做原生頁面（步驟 2）？
2. 加點後要自動 `@talent sync`，還是維持重新登入才生效？
3. 小遊戲要做哪幾款、每日次數上限多少。
4. 獎勵內容（道具／zeny／天賦點）與機率；走信箱還是直接放進背包（NPC 發）。
5. 是否同意抽出客戶端 UI 貼圖，隨 patch 發布。
6. 是否接受改 map-server 原始碼（afui 狀態檔加欄位，要編譯）。
