# FreeRO_UI 客戶端自動掛機懸浮介面技術手冊

> **交接**：2026-10-18 全部進度、部署狀態、正服上線清單與待辦，見 `Pandas-1.2.4\record.md` 最上方「2026-10-18 交接總整」。

> **致後續接手之 AI / 開發者必讀**：  
> 本檔案詳細記錄 `FreeRO_UI.dll` 的架構設計、通訊協定、視窗層級、渲染技術與各功能擴充接頭。  
> 凡涉及本專案之維護、功能擴充或 Bug 修復，請務必先通讀本手冊。  
> 🔧 2026-10-18 autofarmfix2：**完全不使用 API Hook**。伺服器→DLL 改為「伺服器寫該玩家的狀態檔＋DLL 用 HTTP 讀」，見第一、三節。
> ⛔ **核心約束**：修改代碼後，必須先向主人回報修改內容，**只有主人明確說「編譯」時才可執行編譯**！嚴禁未經許可自行編譯。

---

## 一、系統定位與架構設計

### 1. 核心定位
`FreeRO_UI.dll` 是自由仙境（FreeRO）客戶端的原生 Win32 懸浮介面擴充模組。它附著於遊戲主視窗（`freero.exe`），提供免開 NPC 對話框、即時 HUD 懸浮膠囊與視覺化詳細設置面板，與服務端的 `Pandas_AutoFarming_System`（自動練功系統）進行即時雙向聯動。

### 2. 安全/相容原則（2026-10-18 autofarmfix2 修訂）
- ✅ **不使用任何 API Hook**：沒有 IAT/inline hook（Detours、MinHook…），沒有 SetWindowsHookEx 鍵盤鉤子。
- ✅ 不讀寫遊戲記憶體、不竄改 Direct3D 繪圖、不跨進程寫記憶體。
- ✅ 只用一般 Win32 API：
  - 懸浮窗：頂層 ToolWindow（`WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE`，點擊回 `MA_NOACTIVATE` 不搶焦點）。
  - 送指令：`PostMessageW` 模擬 Enter＋打字。
  - 判斷是否在地圖：`GetExtendedTcpTable`（只讀本程序 TCP 連線表，看有沒有連到 `[Advanced] map_ports`）。
  - 判斷是否在打字：背景執行緒每 25ms 以 `GetAsyncKeyState` 輪詢鍵盤按鍵（不含滑鼠鍵；2026-10-18 autofarmfix3：滑鼠移動/點擊不再算打字，避免點「開始掛機」後指令逾時）。
  - 讀伺服器狀態：WinHTTP GET。
- ✅ `resource.rc` 含 `VS_VERSION_INFO`。

### 3. 載入方式：可選載入（DLL 不存在也能開遊戲）
- 舊做法 `inject_pe.py`（匯入表硬性匯入 `FreeRO_UI.dll`）：**DLL 不在時 freero.exe 無法啟動**，已停用，僅留作參考。
- 新做法 `make_test_exe.py`：由「原始」exe（`freero.exe.bak_pre_froui`）新增 `.froui` 區段放入口 stub，
  `pushad → LoadLibraryA("FreeRO_UI.dll") → popad → 跳回原 OEP`。DLL 不存在時 LoadLibraryA 回傳 NULL，遊戲照常啟動。
- `DllMain`：初始化、產生 token → 建立 `UIThread`；`UIThread` 找到遊戲主視窗後建立懸浮窗、指令執行緒 `CmdWorker`、輪詢執行緒 `PollWorker`。

---

## 二、檔案組織與編譯指南

### 1. 專案目錄結構
```
tools/FreeRO_UI/
├── main.cpp           // UI、訊息解析、指令佇列、網路攔截
├── resource.rc        // PE 版本資訊
├── build.bat          // MSVC 2022 x86 Release → out\FreeRO_UI.dll（不會複製到客戶端）
├── make_test_exe.py   // 由原始 exe 產生可選載入版 exe
├── mk_exe.bat         // 呼叫 make_test_exe.py → out\freero_froui_test.exe
├── web\              // 測試用 HTTP 端點原始檔（已放到 C:\xampp\htdocs\api\afui_test\）
├── test\             // 離線/本機測試 t_v2.cpp
├── inject_pe.py       // 舊版硬性匯入（停用）
├── out\              // 編譯/產出
└── README.md
```

### 2. 編譯與測試
```cmd
cd tools\FreeRO_UI
build.bat              :: → out\FreeRO_UI.dll（32 位元）
mk_exe.bat             :: → out\freero_froui_test.exe
```
測試：把 `out\freero_froui_test.exe` 與 `out\FreeRO_UI.dll` 複製到客戶端資料夾後執行（**不要覆蓋 freero.exe**）。
上線正式服前需主人同意，且 map-server、groups.yml、exe、DLL 必須一起更新。

### 3. FreeRO_UI.ini（放在 DLL 同資料夾）
```
[Autofarm]   hp_pct, sp_pct, hp_item, sp_item, heal_hp_pct, fly_sec, target_mode, move_mode, autoloot_mode,
             ground_pickup, loot_storage, escape_hp_pct, escape_mob, atk_key, atk_delay, aoe_mob, aoe_key, aoe_delay
[Position]   relX, relY          （拖曳後存這裡，讀取也只讀這裡）
[Advanced]   map_ports=5121,5122  http_base=http://freero.duckdns.org/api/afui_test  auto_hello=1  debug_log=0（1 時寫 FreeRO_UI.log，token 不會寫進 log）
```

---

## 三、雙向通訊協定

```
FreeRO_UI.dll ──(佇列＋工作執行緒，模擬 Enter＋打字)──> @autofarm ...（含 @autofarm ui <token>）──> map-server
map-server ──(只在有變化時寫該玩家的檔)──> <afui_data_dir>/<md5(token)>.txt（網站根目錄外）
FreeRO_UI.dll ──(每秒 WinHTTP GET)──> http://<主機>/api/afui_test/s.php?t=<token> ──(PHP 讀上面的檔)──> 回傳內容
```
- token：DLL 每次啟動用 `rand_s` 產生 32 位 hex。GM 指令不會廣播給其他玩家；伺服器只用 md5(token) 當檔名；
  `s.php` 必須帶正確 token 才讀得到，檔案本身放在 `C:\xampp\afui_test_data\`（不在 htdocs 底下，網址打不到）。
- 伺服器寫檔時機：`@autofarm ui`、scan、start/stop、set/mset、NPC 對話/輸入框狀態改變（300ms 檢查，只檢查有開 UI 的玩家）。
  沒有全服定時寫檔；玩家下線、`@autofarm ui off`、map-server 關閉時刪檔。不連資料庫。
- 伺服器設定：`conf/import/map_conf.txt` 的 `afui_data_dir:`（沒設定＝功能關閉，`@autofarm ui` 會回覆未開啟）。
- 聊天框不會再出現 `#AFUI` 訊息；`@autofarm ui` 成功時只顯示一行「懸浮窗已連線」。

### 1. 客戶端 → 伺服器（指令佇列）
- UI 執行緒只把指令放進佇列；`CmdWorker` 只有在下列條件全部成立才送出：
  map 連線 ≥5 秒、狀態檔 3 秒內讀到過、伺服器回報沒有 NPC 對話/選單/輸入框/開店、玩家 1.5 秒內沒有鍵盤/滑鼠輸入、視窗未最小化。
- 登入/選角畫面不會打字；條件 15 秒內不成立就丟棄並提示。UI 執行緒沒有 Sleep、不用 AttachThreadInput。
- 自動同步：看到 map 連線約 1.5 秒、且短暫無輸入後自動送 `@autofarm ui <token>`（`auto_hello=1`；每條連線最多數次）。狀態檔連續讀不到會重新同步。
- **gone 防抖（2026-12-03）**：`GetExtendedTcpTable` 失敗不當斷線；查表成功但連續約 8 秒找不到 map 埠才認定 `gone` 並重送 hello。避免 TCP 表瞬間漏列導致聊天框刷 `@autofarm ui <token>`。
- 防刷頻：尾端輪流加 0~2 個空白。

| 指令 | 說明 |
|---|---|
| `@autofarm start` / `stop` | 啟動/停止（冪等） |
| `@autofarm ui <token>` / `ui off` | 開啟/關閉本玩家的狀態檔（開啟時寫入狀態、設定、補品；DLL 自動送） |
| `@autofarm scan` | 回傳背包補品（2 秒冷卻） |
| `@autofarm set <項目> <值>` | 設定單一項目（長名或短名皆可） |
| `@autofarm mset k=v k=v ...` | 一次設定多項（「保存並套用」只送有變更的項目，每句 ≤60 字） |

項目與範圍（UI 與伺服器一致）：
`hp`/`sp`/`heal_hp`(he) 0~99、`hp_item`(hi)/`sp_item`(si) 道具 ID（伺服器驗證存在）、`fly`(fl) 0 或 3~300、
`target`(tm) 0~2、`move_mode`(mm) 0~1、`autoloot`(al) 0~4（一般玩家可用，2 秒冷卻）、`ground_pickup`(gp) 0~1、
`loot_storage`(ls) 0~1（VIP 功能）、`escape_hp`(eh) 0~99、`escape_mob`(em) 0~20、`atk_key`(ak)/`aoe_key`(xk) 0~9、
`atk_delay`(ad)/`aoe_delay`(xd) 0~60、`aoe_mob`(am) 0 或 2~10。

### 2. 狀態檔內容（全 ASCII，一行一筆）
| 行 | 說明 |
|---|---|
| `S run= rem= vip= busy=` | 狀態（`vip=0` 一般玩家、`vip=1` VIP；rem=-1 不限時；busy=1 表示 NPC 對話/輸入框中） |
| `C hp= sp= hi= si= he= fl= tm= mm= al= gp= ls= eh= em= ak= ad= am= xk= xd=` | 目前設定（al=-1 表示自訂拾取） |

`S` 與 `LF`/`LO`/`LS` 的 VIP 欄位採二分制；部署時須同步更新 map-server 與 DLL，避免新舊狀態檔協定不一致。
| `PB` / `H id:數量 ...` / `X id:數量 ...` / `PE` | 補品清單開始 / HP / SP / 結束 |

### 3. 正式服上線需要
- 正式服 map-server 換新版，`開服\conf\import\map_conf.txt` 加 `afui_data_dir:`（建議另開資料夾，例如 `C:/xampp/afui_data`）。
- htdocs 另建正式用端點（例如 `htdocs/api/afui/s.php`，指向上面的資料夾；要放在 `/api/` 等已排除 3338 代理的路徑下，否則會被 `ProxyPass /` 轉走），DLL 的 `http_base` 改成該網址。
- 一起更新 groups.yml、客戶端 exe、DLL；正式服上線前需主人同意。

### 4. 快捷鍵技能限制（伺服器）
F1~F9 只接受攻擊技能（拒絕輔助、陷阱、牆/傳送/聖域/召喚等），施放間隔至少 max(300ms, 技能延遲)。

## 四、視窗架構與繪圖渲染

### 1. 主懸浮按鈕 HUD (`FreeRO_AutofarmBtn`)
- **視窗類別**：`FreeRO_AutofarmBtn`。
- **視窗尺寸**：寬 195 px、高 42 px。
- **視覺排版**：
  - **左半部（狀態膠囊）**：
    - 第一行：發光狀態燈號（綠燈=掛機中、灰燈=未啟動）＋ 文字標籤。
    - 第二行：即時動態時數（`⏱ 02:15:30` 或 `⏱ 剩餘: 不限時`）。
    - 點擊行為：切換掛機狀態（送出 `@autofarm start` / `@autofarm stop`）。
  - **右半部（設置按鈕）**：
    - `[ ⚙ 設置 ]` 按鈕，點擊彈出/收回詳細設置面板。
  - **位置記憶與拖曳**：
    - 按住移動超過 4px 才算拖曳；放開且沒拖曳才算點擊。放開時把相對座標（`relX`, `relY`）存到 `FreeRO_UI.ini` 的 `[Position]`。
    - 尚未進入地圖時懸浮窗隱藏。

### 2. 詳細設置面板 (`FreeRO_SettingsWnd`)
- **視窗類別**：`FreeRO_SettingsWnd`。
- **視窗尺寸**：寬 380 px、高 510 px（底部 476~502 為提示列）。
- **視覺風格**：現代深色科技感主題，雙緩衝 GDI 繪圖，抗鋸齒微軟正黑體。
- **分頁架構（Tab 系統）**：
  - **Tab 0: `[ ⚔️ 戰鬥補給 ]`**
    - HP 喝水門檻 (%) 與 HP 補品下拉選單
    - SP 補魔門檻 (%) 與 SP 補品下拉選單
    - 智能治癒術門檻 (%)
    - 目標偏好切換（主動怪優先 / 近怪優先 / 全部魔物）
    - 移動模式切換（巡邏尋怪 / 原地警戒）
  - **Tab 1: `[ 🎒 拾取保命 ]`**
    - 全自動拾取模式下拉選單（全部 / 僅卡片 / 裝備與卡片 / 稀有物 / 關閉）
    - 主動撿取地面物（走過去撿地面積存物品）
    - 拾取入個人倉庫（VIP 功能）
    - 無怪自動瞬移秒數
    - 低血瞬移逃跑（一般玩家可用）
    - 被圍瞬移逃跑（一般玩家可用）
  - **底部狀態列**：醒目顯示「`⏱ 今日剩餘掛機時數：XX:XX:XX`」。

---

## 五、自製 GDI 下拉選單（重要技術防坑）

### 1. 為何禁止使用 Win32 傳統 TrackPopupMenu / ComboBox 控制項？
- RO 客戶端使用 Direct3D / DirectX 進行獨佔或無邊框渲染。
- 標準 Windows Popup 選單容易因 DirectX 繪圖管線交錯而發生 Z-Order 顛倒，選單會直接被蓋在遊戲畫面之後，玩家完全看不到也點不到。

### 2. 解決方案：視窗內建雙緩衝下拉選單
- **繪圖實作**：在 `SettingsWndProc` 的 `WM_PAINT` 最末端繪製 `g_openDropdown`。
- **全圖層最高優先權**：下拉選單作為 `SettingsWnd` 內部頂層矩形繪製，100% 絕對置頂。
- **互動特性**：
  - 滑鼠移動高亮：`WM_MOUSEMOVE` 判定行數並局部重繪。
  - 滑鼠滾輪捲動：`WM_MOUSEWHEEL` 支援多項目平滑捲動。
  - 外部點擊關閉：點擊下拉框以外任何區域自動關閉選單。

---

## 六、補品清單讀取與智慧切換機制

### 1. 客戶端中文名稱解析順序
1. **優先查詢**（相對 exe 資料夾）`System\iteminfo_sak.lub`，其次 `System\iteminfo.lub`：
   以次項目標記 `\n[` 作為邊界，擷取 `identifiedDisplayName`，使用 CP950 解碼，確保顯示名稱與玩家客戶端完全一致。
2. **次之查詢** 內建靜態備援表 `GetFallbackItemName`（涵蓋自創無限水 39001～39012 與常用藥水）。

### 2. 智慧合併與置頂規則
- **持有中的無限藥水**：置於清單頂端，文字標記為 `★ [無限] 名稱 [已持有]`。
- **持有中的普通藥水**：緊接其後，文字標記為 `名稱 [持有: X]`。
- **預設常用補品（身上未持有）**：保留在清單下方，文字標記為 `名稱 (0)`，允許玩家隨時選取。

### 3. 缺水自動切換保護
- 當玩家設定的補品（例如白色藥水）在背包中數量為 0 時：
  面板自動改選身上持有的**無限藥水**（其次一般藥水），標示「有未套用變更」；按「保存並套用」才送到伺服器。

---

## 七、後續接手擴充：快捷鍵（FX）技能系統規格

> 根據主人指示，攻擊技能不再採用「挑選絕招清單」的繁瑣模式，全面升級為「**綁定快捷鍵 (F1～F9) 施放**」。

### 1. 功能規劃規格
玩家將技能（無論是自創旋風斬、狂擊、暴風雪、二連矢等）放置於遊戲內快捷列 F1～F9：
- **單體攻擊技能**：
  - 設定參數：`atk_key` (0=無, 1..9 對應 F1..F9)
  - 施放延遲：`atk_delay` (0..60 秒；**0 代表技能 CD 與後搖動作結束後立即施放**)
- **範圍群體技能**：
  - 觸發條件：`aoe_mob` (0=停用, ≥2..10 隻怪)
  - 設定參數：`aoe_key` (0=無, 1..9 對應 F1..F9)
  - 施放延遲：`aoe_delay` (0..60 秒；**0 代表技能 CD 與後搖動作結束後立即施放**)

### 2. 服務端對接點（`src/map/pc.cpp`）
- 伺服器已內建玩家快捷鍵陣列 `sd->status.hotkeys[0..8]`（0 對應 F1，8 對應 F9）。
- `sd->status.hotkeys[idx].type == 1` 代表該欄位為技能。
- `sd->status.hotkeys[idx].id` 為技能 ID，`sd->status.hotkeys[idx].lv` 為技能等級。
- 戰鬥決策流程：
  1. 偵測角色周圍 5 格內魔物數量是否達到 `aoe_mob`。
  2. 若達到且 `aoe_key > 0`，讀取對應快捷鍵之技能直接施放，並設定延遲計時器。
  3. 若未達條件，且 `atk_key > 0`，讀取單體攻擊快捷鍵之技能施放，並設定延遲計時器。
  4. 若無技能或冷卻中，則維持普通物理攻擊。

---

## 八、注意事項與安全守則

1. **嚴禁未經主人同意擅自編譯**：
   - 每次修改代碼後，必須詳細說明變更細節與影響。
   - 只有主人明確下達「編譯」指令後，才能執行 `build.bat` 或 `安全編譯.ps1`。
2. **NPC 檔案編碼禁忌**：
   - 若後續擴充涉及 `npc/**/*.txt`，必須嚴格遵守 Big5 / CP950 + CRLF 位元組處理規則，嚴禁使用 UTF-8 編輯器直接存檔。
3. **即時記錄更新**：
   - 完成任何修改動作後，請務必即時寫入 `record.md`，維持文件的完整性與可追溯性。

## 2026-10-18 afparity（隨身管家功能補齊＋輪詢降載）

* 設定視窗 460×540，**8 個分頁**（2026-10-18 23:5x 拿掉「F鍵」分頁，改用「攻擊」6 招；內部分頁編號 3 保留不顯示）：補給、拾取（按「保存並套用」用 mset 送出，不含 F 鍵欄位 ak/ad/xk/xd/am/ks/xs）；自訂拾取、輔助技能、攻擊 6 招、輔助道具／自動補彈藥、名單（遇怪逃離／只打／不打）、其他（自動輔助開關、遠程倉庫 0~3、開隨身管家）點選就送，數值調整 0.7 秒後合併送出。連線後若伺服器上 F 鍵技能（atk_key／aoe_key）非 0，每條 map 連線自動送一次 `@autofarm mset ak=0 xk=0` 關掉。伺服器 F 鍵程式碼保留（玩家仍可手打 `@autofarm set ak N`）。
* **2026-11-20**：輔助道具候選／備援中文名支援 **39489～39494**（九轉還魂丹／大還丹）＋**12020 暗水**；實際「狀態消失才再喝」由 map-server `pc_autofarm_assist_item_sc`（`SC_FR_NINE_REVIVAL`／`SC_FR_GREAT_RESTORE`／`SC_ENCHANTARMS`）判斷，需編譯 map＋重建本 DLL。品級自選：把想喝的小／中／大放進輔助槽即可（同系共用一個 SC，身上已有就不重喝）。暗水腳本為 `itemskill ITEM_ENCHANTARMS`（無 `sc_start`），須硬對 SC。
* 伺服器指令：`@autofarm sup <1~10> <技能> <等級> <SP%>`、`atk <1~6|all> <技能> <等級> <暫停秒> <SP%>`、`item <1~5|all> <道具>`、`list <flee|only|skip> <add|del|clear|on|off> [魔物]`、`loot rate N | type ±N/reset | id ±ID/reset | off`、`assist on|off`、`storage 0~3`、`butler`、`skills`、`mobs`；`mset` 新增 ks xs aw at aq。
* 狀態檔新增行：C 行 ks xs aw at aq as；SUP、ATK、ITM、SN（技能名 hex）、LF/LO/LS（on、vip=0/1、id:名稱hex；0 一般玩家可用、1 僅 VIP）、AL（rate type ids）；PB..PE 內 I（輔助道具候選）V（背包道具）；KB/K id:lv:cat:名稱/KE（`@autofarm skills`）；MB/M id:名稱/ME（`@autofarm mobs`）。名稱以 hex 傳，DLL 先試 UTF-8 再用 CP950。
* 輪詢（事件驅動）：只在事件時讀狀態檔——hello／任何指令或設定送出後約 1 秒（整批送完只讀一次）、送指令前狀態超過 3 秒沒更新（先確認沒在 NPC 對話）、本機剩餘時間倒數到 0、換 map-server 或重登（偵測到新的 map 連線）；其餘時間每 `poll_sec` 秒（預設 60，20~120）保底讀一次，±3 秒隨機。讀取失敗 5 秒後重試，連續 3 次失敗才算斷線並重新同步。剩餘時數用上次伺服器值在本機每秒倒數。
* 靜態狀態檔（**預設關閉**，ini `[Advanced] static_base=none`，只用 `s.php`）：設成網址或 `default`（＝`<http_base>/d`）後先 GET `<static_base>/<md5(token)>.txt`，帶 If-None-Match，沒變回 304；失敗改讀 `s.php`，連續 3 次靜態失敗而 s.php 成功 → 10 分鐘內只用 s.php。網站端尚未部署（`web/d/` 未放到 htdocs，`afui_data_dir` 未改，htdocs 的 s.php 仍是舊版）。
* build.bat 加 advapi32.lib（md5 用 CryptoAPI）。
