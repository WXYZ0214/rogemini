---
name: npc-script-edit
description: >-
  修改或繁體化 rAthena NPC 腳本（Big5 編碼、單行 query_sql、close2 官方語法、
  @reloadnpcfile／正式服逐檔重載、掛機/VIP parse 除錯）。Use when editing npc/*.txt, mes/select,
  vip_autofarm, autofarm_toggle, Function not found, Unexpected newline, infinity loop,
  NPC 亂碼, 攻城掠地.txt, 繁體化腳本, input/close2 順序, or 輸入後對話框沒有按鈕.
---

# NPC 腳本修改

## 00. 改 NPC 前後必跑的編碼檢查（每次、每個檔）

`npc/**/*.txt` 是 Big5／CP950＋CRLF。**禁止 `StrReplace`／`Write`／編輯器存檔／Python 文字模式寫入**（Cursor hook 會直接擋編輯工具）；只能位元組改（見 §1）。

```powershell
cd C:\Users\adi\Desktop\Pandas-1.2.4
python tools\check_npc_encoding.py npc\custom\某檔.txt   # 改前：必須「嚴重 0」；不是 0 就先還原，別在壞檔上改
Copy-Item npc\custom\某檔.txt "npc\custom\某檔.txt.bak_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
# …位元組方式修改…
python tools\check_npc_encoding.py npc\custom\某檔.txt   # 改後：嚴重 0，且不能多出 MIXED／UTF8 注意
```

改後若出現 FFFD／BOM／單獨 LF 變多 → **立刻用剛才的 `.bak_*` 位元組還原**，不要 reload。收到 hook 警告「NPC 編碼檢查不合格」也一樣。

## 0. 強制第一步（每次）

**先 Read 專案根目錄 [`NPC語法.md`](../../../NPC語法.md)**（變數範圍、流程控制、常用指令完整參數、事件標籤、Pandas 稱號／autofarm、常見坑）。

- 參數仍不清楚 → 再查 `doc/script_commands.txt`（搜 `*<指令>`）或 `doc/pandas_script_commands.txt`
- 參數簽名權威 → `src/map/script.cpp` 的 `BUILDIN_DEF`

未讀 `NPC語法.md` 不要大段新寫或重構腳本。

## 何時讀本 skill

- 改／繁體化 `npc/**/*.txt`
- `mes` 亂碼、`query_sql` parse 失敗、`Function not found! [autofarm_toggle]`
- 掛機選單卡住、對話無按鈕

規則：`.cursor/rules/npc-script.mdc`（總則：編碼／繁體化／熱載）、`npc-script-syntax.mdc`（單行 SQL／close2／parse）。舊 `npc-scripts`／`npc-script-encoding` 已是 stub。

---

## 1. 編碼（Big5）— 防亂碼

本服中文 NPC（含 `vip_autofarm.txt`）多為 **Big5**。

| ❌ 錯誤 | ✅ 正確 |
|---------|---------|
| UTF-8 整檔覆寫 | 只改 ASCII 行；或 Latin1 1:1／Big5(CP950) 存回 |
| 無備份直接存 | 先 `.bak` |
| 用 StrReplace／Write 等 AI 編輯工具直接改 Big5 檔（工具以 UTF-8 存） | 用下方 PowerShell Latin1 或 Python bytes 替換 |

**血淚**：`npc/custom/攻城掠地.txt` 測服已 7 次被存成 UTF-8（中文全變「�」），每次都得從備份／正式服同版還原；最近兩次是 Cursor 重啟時把開著的分頁以 UTF-8 存回（主人沒開也會壞），所以**不要在編輯器分頁開 npc txt**。**每次存檔後必驗**：`EF BF BD` 數＝0、無 BOM、CRLF 未變 LF、CP950 解碼正常、與備份比只差預期行（指令見 `.cursor/rules/encoding-and-file-ops.mdc`）。例外：`npc/scripts_custom.conf` 是 UTF-8。

改完進遊戲看 `mes`／`select` 是否正常中文。客戶端 lub 另見 skill `client-encoding`。

```powershell
$path = "C:\Users\adi\Desktop\Pandas-1.2.4\npc\custom\某檔.txt"
Copy-Item $path "$path.bak_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
$latin1 = [System.Text.Encoding]::GetEncoding("ISO-8859-1")
$t = $latin1.GetString([System.IO.File]::ReadAllBytes($path))
# 只替換確認安全的片段後：
[System.IO.File]::WriteAllBytes($path, $latin1.GetBytes($t))
```

---

## 2. 繁體化邊界

| 可改 | 不可改 |
|------|--------|
| `mes`／`select`／`dispbottom`／`waitingroom` 字串 | 函數名、變數、指令、陣列、標籤 |
| NPC 顯示名稱（若無外部引用；若有 `duplicate`/`donpcevent`/`enablenpc`/`disablenpc`/`getnpcid` 引用則須保留或同步全處） | 顏色碼 `^RRGGBB` |

---

## 3. 官方語法（必守）

細節與參數表見 **`NPC語法.md`**；禁止自創寫法。

### 3.1 `query_sql` 單行

字串內換行 → `Unexpected newline at string` → **整檔未載入** → 後段 function 全沒了。

```
// ❌
query_sql("UPDATE t SET col = NULL
WHERE id="+.@id);

// ✅
query_sql("UPDATE t SET col = NULL WHERE id="+.@id);
```

結尾引號／括號齊全：`NULL");`。

### 3.2 `mes` 收尾與 `close2`

`mes` 後必須有 `next`／`select`／`close`／`close2`／`end`。

長運算（如 `moblist_normalize` 掃 1001–3999）在對話開著時跑會卡住：

```
// ✅ 關窗再算，結果用聊天列
mes "處理中…";
close2;
callfunc "某個重運算";
dispbottom "完成。";
return;  // 或 end，依上下文
```

勿無視窗再 `close`。

### 3.3 ⚠ `input` 前禁止 `close2`（硬規則）

順序只能是 **`mes` → `next` → `input` → `close2`**。

```
// ✅ GOOD
mes "請輸入道具編號：";
next;                   // 玩家按下一步
input .@id, 1, 999999;  // 彈輸入框
close2;                 // 輸入完成後才清狀態

// ❌ BAD
next;
close2;                 // 先清掉對話狀態
input .@id, 1, 999999;  // 輸入完視窗狀態回不來
mes "結果…";            // 這個視窗沒有任何按鈕
```

**症狀：** 輸入完之後的對話框只有 `mes` 文字，**沒有 Next、沒有關閉鈕、`select` 選單也送不出**，玩家只能重登。**map-server 不會噴任何 parse error**，很容易被誤判成源碼或封包問題——看到「輸入後對話卡死」先查這個順序。

§3.2 的兩種 `close2` 用途（扣券發獎前關窗、長運算前關窗再 `dispbottom`）與 `input` 無關，照舊。

案例：`npc/custom/服飾抽獎.txt` 的 `S_Pick`（指定兌換）／`S_Query`（查詢服飾）。詳見 `NPC語法.md` §5 `input`。

---

## 4. 標準改檔流程

1. **Read `NPC語法.md`**；確認需求（不猜）；不確定測服／開服先問主人
2. 小段修改；新自製檔用**繁中檔名**，註冊 `npc/scripts_custom.conf`
2-1. 有 `input` 的段落逐一檢查順序：`mes`→`next`→`input`→`close2`（§3.3）
3. **測服**改完 → 驗編碼（§1）→ GM `@reloadnpcfile <檔>`（或 `@reloadscript`；純腳本不關服、不編譯）
3-1. **自檢＋模擬（必做，2026-12-15）**：依 `.cursor/rules/npc-script-selfcheck.mdc`——編碼 strict、載入看 OnInit／無 parse、模擬正常走完／ESC／登入彈窗延遲／負重先於刪物／**一次發 2+ 件須合併 checkweight＋邊界推演**／防複製；未過不得同步正式或發「已生效」
4. 正式也壞／主人下令同步 → 依 `.cursor/rules/prod-partial-sync.mdc`（備份、MD5 三方比對、位元組複製；`開服\npc\scripts_custom.conf` 只能逐行改）→ 依 `prod-hot-reload.mdc` 用主控台 `@reloadnpcfile`；**正式禁止全域 `@reloadscript`**（會重置綿綿島、副本、道館、活動計時器）；勿自動部署整包；熱載後再確認 OnInit
5. 寫 `record.md`（含自檢／模擬一句）；相關功能 md 有變則同步

危險腳本（`bank.txt` 等）在 conf 被註解者，啟用前先修漏洞（見 `規則.md`）。

---

## 5. 掛機／VIP 腳本除錯（autofarm）

症狀：「開始掛機」沒反應、選單卡死、`Function not found! [autofarm_toggle]`。

**優先查腳本 parse，不要先猜 C++ 死鎖。**

1. 開 **map-server 視窗／log**，搜：
   - `Unexpected newline at string`
   - `parse`
   - `Function not found! [autofarm_toggle]`（或 `moblist_normalize` 等）
2. 開 `npc/custom/vip_autofarm.txt`：所有 `query_sql("` 是否**單行**、引號是否齊
3. `autofarm_toggle` 流程是否：`close2` → normalize／start → `dispbottom`（無多餘 `close`）
4. 修完比對 MD5；主人下令後同步 `開服\npc\custom\vip_autofarm.txt`，測服遊戲內、正式主控台各自 `@reloadnpcfile npc/custom/vip_autofarm.txt`（正式不用全域 `@reloadscript`）
5. 中文變亂碼 → 回頭查編碼（§1），可能被 UTF-8 蓋過

Pandas 指令：`autofarm_start`／`stop`／`reload` 等見 **`NPC語法.md` §15.2**；系統文件：`自動練功系統.md`、`VIP系統.md`。C++ 掛機需 `#ifdef Pandas_AutoFarming_System` 時另走 `compile-and-deploy`（須主人同意編譯）。

### 介紹獎勵

機器序號綁定**已作廢**；勿再查序號。防刷：IP／MAC／達標門檻等。

---

## 6. 相關坑（近期）

- **武器升階 `$FRW_<unique_id>`（mapreg）**：刪裝／丟棄／打洞失敗未清會成 orphan；改相關腳本見 `武器升階.md`（`F_FRW_Clear`、禁丟 Filter）。
- **榮耀戰之傷／BG**：`mf_battleground` 後勿再呼叫 `OnAgitStart`／`GvgOn`（會清 BG 旗→`bg_join` 全滅）；見 `假城戰.md`。
- **副本對話與 NPC 卡死（2026-12-07 莎拉的記憶／莎拉與芬尼爾實例）**：
  - **`OnTouch:` 內禁止 `sleep2`**：如過場泡泡 NPC（`Sara Irene#talk01..13`）在 `OnTouch:` 用 `sleep2`，會把玩家腳本 RID 鎖在觸發器上，連續觸發或點擊主線 NPC 時對話直接卡死；改用 `npctalk`＋`initnpctimer`＋`disablenpc` 即時結束。
  - **正在對話的 NPC 禁止在 `close`/`close2` 前自我 `disablenpc`**：對話中先 `OnDisable` 再 `close2; cutin ...,255;` 易讓視窗／立繪卡住；自我 `OnDisable` 必須放在 `close2;`（與 `cutin ...,255;`）**之後**、`end;` 之前。
  - **MVP 後禁止長時 `setpcblock PCBLOCK_NPC`＋`cutin` 彈窗鎖人**：如 `#glast_event_24` 鎖 21 秒會讓玩家誤判卡死而強登；且所有副本地圖（`1@sara`、`1@glast` 等）務必補齊 `mapflag nosave SavePoint`、`nomemo`、`noteleport`、`nobranch`，防止異常重登卡在空副本地圖。
- **新增腳本／副本標準注意**：
  1. 新檔一律 **CP950＋CRLF**（`npc/custom/<繁中檔名>.txt`），先跑 `check_npc_encoding.py --strict` 再進 `npc/scripts_custom.conf`（UTF-8）。
  2. 正式服新增腳本：逐行同步 `開服\npc\scripts_custom.conf` 後用 `@loadnpc` 載入，**禁止全域 `@reloadscript`**。
  3. 有領獎／發裝者先 `checkweight` 再扣物／扣點；有 `input` 必守 `mes`→`next`→`input`→`close2`；有 `query_sql` 必單行。
  4. 客戶端隨機屬性／道具說明同步改完後，務必 **patch＋webdata 雙端發布**。

### 6-1. 寫／改腳本高頻地雷檢查表（2026-12 實戰必驗）

1. **`next`／`select`／`menu`／`sleep2` 會重置引擎狀態**：
   - **`freeloop(1)` 會被重置**：長迴圈內若有 `next`/`select`，恢復後必須重新執行 `freeloop(1);`；背包過濾優先用 `getinventorylist`（勿空掃數千筆靜態表，避免 `infinity loop`）。
   - **`getarg()` 會失效**：函式內只要會跨過 `next;`，開頭必先存進區域變數（例：`.@npc_name$ = getarg(0);`），禁止在 `next;` 後再呼叫 `mes getarg(0)`。
2. **R 版化（`RENEWAL_CAST`）替身／NPC 施法**：
   - `unitskilluseid`／`unitskillusepos` 的 `casttime` 傳 `0` 或省略時，在 `RENEWAL_CAST` 下 `skill_castfix` 會回傳完整詠唱秒數且 `skill_vfcastfix` 跳過 `BL_MOB`（`UMOB_DEX 150` 已無效），走位 `unitwarp` 還會觸發 `unit_skillcastcancel` 中斷詠唱；**需要瞬發時必傳 `-20`（或 `-50`）**。
3. **`setbattleflag` 不可硬寫死 `100`**：
   - 調整經驗或掉落倍率時，必先在 `OnInit` 用 `getbattleflag(...)` 讀取基準值再乘百分比，不可寫死 `100`（會把 6000%/4000% 覆寫砍低）。
4. **`OnNPCKillEvent` 事件佇列上限只有 2 格**：
   - 禁止在 `OnNPCKillEvent` 內放 `sleep2`、對話或重運算，並避免多支腳本同時掛載 `OnNPCKillEvent` 造成「玩家的事件佇列已滿」。
5. **對指定玩家操作先驗 `attachrid`**：
   - `isloggedin(.@aid, .@cid)` 在換圖／登出瞬間仍可能讓 `bonus_script_getid` 找不到角色；改用 `if (!attachrid(.@aid, 0)) return;` 確認後再執行，結束記得 `detachrid;`。
6. **副本 `instance_enter` 與 `instance_npcname`**：
   - `instance_enter` 後先取有效 `.@iid = instance_id(IM_PARTY)` 並檢查 `instance_mapname(..., .@iid) != ""` 與 `instance_npcname(..., .@iid) != ""`，再執行 `warp`／`donpcevent`（避免 `instance_id: 0`）。
7. **`disable_items` 與扣款／消耗前防呆**：
   - `disable_items;` 的每條離開路徑（含 `close`／`close2`／`warp`／`return`）都必配 `enable_items;`。
   - 扣 Zeny、點數、物品或執行 `hommutate` 前，必先檢查背包道具數量（`countitem`）與負重空間（`checkweight`）；轉蛋／開箱／抽獎類須按**最重獎項重量與最大格數**預檢（不可只用輕量佔位道具，以免超重發獎失敗卻已扣物）。
   - **一次 `getitem` 2 件（含）以上**（或迴圈連發多件再寫完成旗標）：**必須**單次 `checkweight(id1,qty1,id2,qty2,...)` 合併檢查；禁止逐件 `checkweight` 後連續 `getitem`。失敗→整筆不發、不寫旗標；自檢必推演「只剩 1 格／負重只夠 1 份」。
8. **高頻計時器與登入效能（800 人基準）**：
   - 沒人使用時應 `stopnpctimer`（不可讓 `250ms`/`500ms` 迴圈全天候空轉）；`OnPCLoginEvent` 與整點排程避免 N+1 `query_sql`，多利用帳號／`@` 變數快取。
9. **Big5 `0x5C` 尾碼注意**：
   - 嚴格走位元組／CP950 寫入並跑 `python tools\check_npc_encoding.py <檔>`；若 Big5 字尾位元組為 `0x5C`（`\`）緊貼結尾 `"` 會造成字串跳脫錯誤，改寫時需留意。
10. **附魔／拆卡／打洞類 NPC 禁止 `delequip`＋`getitem2`**：
   - 刪裝重發會洗掉裝備原本的**隨機附魔、評級、綁定狀態與 `unique_id`**；應改用原地修改卡槽／屬性指令處理，不可整件刪除重建。
11. **對話／公告顯示道具名不可直接依賴 `getitemname()`**：
   - 官方 `item_db` 多為英文名稱，對話／公告直接呼叫 `getitemname(<id>)` 會印出英文；應改用繁中對照函式（如 `F_ItemCn_All`）或明確中文名稱。
12. **跨檔函式改名／改參數必同步全部呼叫端或保留完整橋接**（2026-12-19 互檢）：
   - 不可只改核心檔函式名／參數（例：`F_TG_Roll` → `F_TG_RollTier`）而遺漏其他檔舊呼叫；熱重載當下舊函式還在記憶體不會報錯，**下次重開 `map-server` 就會 `Function not found`**。橋接函式也必保留 `is_mine` 等模式參數（防自動挖礦漏掉「珍減半／絕歸零」）。
13. **對照表陣列全區段不可漏填**：
   - 依道具 ID 偏移查名稱陣列（如 `$@TG_NM$[id - 39700]`）時，每個區段（含 `39720～39739` 獸皮類）都要檢查是否填滿，避免 NPC 選單顯示空白。
14. **委託看板防競態複製＋過期退實體**：
   - `select` 選單跨越玩家操作時，建立選單當下記錄唯一 ID（`$TG_ORD_ID`）與裝備當下狀態（詞條 ID＋等級），選後與確認後各重驗一次：防止「開著選單→對方取消退款→再接單」或「做完後用舊選單重複退款」的複製漏洞。
   - 掛單須記錄 `$TG_ORD_TIME`（7 天過期自動從接單看板下架），取消時須退回實體道具（不可只退暫存 `@` 變數，免得離線消失）。
15. **保底／祝福值綁定目標等級、消耗品檢查上限**：
   - 保底值必須記錄並限定目標等級（`TG_BLESS_LV`），不可跨等級共用（防玩家用低階失敗洗滿保底衝 10 級）。
   - 回復類道具（如精力丹）必先檢查上限（`F_TG_EnCap()`），已滿退還且不扣每日次數，回復後封頂不溢出。
16. **NPC 編號解析支援雙位數＋重生座標連通檢查**：
   - `duplicate` 數量達 10 個以上時，**禁止** `atoi(charat(.@u$, 4))`（`#10` 會被截成 `1` 與 `#1` 撞鍵），改用 `atoi(substr(.@u$, 4, getstrlen(.@u$) - 1))` 並將 `.@key`／陣列索引乘數改 `* 100`。
   - 野外採集點必用 `db/re/map_cache.dat` 驗證從傳送點出發**同區連通可達**（不可跨河／落在孤島斷崖）且半徑適中。
17. **`item_db.yml` 賣價與 `NoSell` 位置**：
   - `Buy: 0` 時 `Sell` 不得大於 `0`（否則引擎警告並強制設為 `1z`）；禁止賣 NPC 應設 `Sell: 0` ＋ `Trade: NoSell: true`（`NoSell` 在 `Trade:` 底下，不在 `Flags:` 下）。
18. **`picklog` 查詢禁對正式 `3306` 用時間做全表掃描**：
   - `picklog` 主鍵為 `id`、`time` 無索引；直接對正式 `3306` 跑 `WHERE time >= ...` 會全表掃描造成卡頓，必從當日備份查（見 `query-from-backup.mdc`）。

## 7. 勿重複做的事

- 客戶端 patch／webdata 發布 → 既有 `client-patch-update`／`publish-only-on-request`
- 關服編譯部署 → `compile-deploy`（須主人下令）
