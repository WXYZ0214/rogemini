# NPC 腳本語法手冊（自由仙境／Pandas）

> **寫腳本必讀。** 改／新增 `npc/**/*.txt` 前先讀本檔；完整指令清單仍以本機 `doc/script_commands.txt`、`doc/pandas_script_commands.txt` 與 `src/map/script.cpp`（`BUILDIN_DEF`）為準。  
> **最後更新：** 2026-09-23  
> **適用：** Pandas-1.2.4（rAthena 衍生，PACKETVER `20250716`，Pre-Re）

---

## 0. 本服慣例（醒目｜必守）

| 項目 | 規定 |
|------|------|
| **編碼** | 中文 NPC（尤其 `npc/custom/*.txt`）多為 **Big5（CP950）**；禁止 UTF-8 整檔覆寫（會亂碼） |
| **繁體化範圍** | **只翻** `mes`／`select`／`prompt`／`dispbottom`／`waitingroom` 與 NPC 顯示名；**不翻**函數名、變數、指令、陣列、標籤 |
| **顏色碼** | `^RRGGBB` 保留（如 `^FF0000`）；改完記得 `^000000` 還原 |
| **`query_sql`** | SQL 字串必須 **單行**；字串內換行 → `Unexpected newline at string` → **整檔未載入** |
| **`close`／`close2`** | 有對話視窗時用官方語法收尾；長運算先 `close2` 關窗再算，結果用 `dispbottom`，**勿再 `close`** |
| **`input` 與 `close2` 順序** | 只能 `mes` → `next` → `input` → `close2`；**`close2` 絕不可寫在 `input` 前**，否則輸入完視窗狀態回不來（無 Next／無關閉／選單送不出）。見 §5 `input` |
| **生效方式** | 純腳本：測服 `@reloadnpcfile <檔>`（或 `@reloadscript`；**不關服、不編譯**）；**正式服禁止全域 `@reloadscript`**，只能主控台逐檔 `@reloadnpcfile`／`@unloadnpcfile`＋`@loadnpc`（`.cursor/rules/prod-hot-reload.mdc`） |
| **存檔驗證** | AI 編輯工具（StrReplace／Write）以 UTF-8 存檔會毀掉 Big5 中文；改完必查無 `EF BF BD`、無 BOM、CRLF 不變（`encoding-and-file-ops.mdc`）；`scripts_custom.conf` 例外是 UTF-8 |
| **迴圈上限** | 一次執行超過 `check_gotocount` 2048 次跳轉會 `infinity loop !` 中止；大迴圈／計時器主迴圈用 `freeloop(1)`，離開時還原（攻城掠地、天賦都踩過） |
| **環境** | 預設改 **Pandas（測服）**；正式 **開服** 須主人下令再同步；不確定先問 |
| **效能** | 目標約 800 人在線；高頻路徑（戰鬥／道具／OnNPCKill）**少 SQL**，用 `@`／`.@` 快取 |
| **新檔** | 自製檔用**繁中檔名**，並在 `npc/scripts_custom.conf` 註冊 |
| **禁止自創語法** | 參數、寫法以官方／Pandas 文件為準，勿發明指令 |

相關 Cursor：rule `npc-script.mdc`（總則）＋`npc-script-syntax.mdc`；skill `npc-script-edit`。（`npc-scripts`／`npc-script-encoding` 已 stub）

---

## 1. 權威來源與如何搜尋

| 來源 | 路徑／網址 | 用途 |
|------|------------|------|
| rAthena 指令手冊（本機） | `doc/script_commands.txt`（約 1.1 萬行） | **完整**官方指令說明 |
| Pandas 專用指令 | `doc/pandas_script_commands.txt`（Big5） | Pandas 擴充指令 |
| 指令註冊／參數簽名 | `src/map/script.cpp` 內 `BUILDIN_DEF(name,"...")` | 參數型別最準 |
| 常數／特殊變數 | `src/map/script_constants.hpp` | `BC_*`、`EQI_*`、`SC_*`、`UMOB_*` 等 |
| Pandas 開關 | `src/config/pandas.hpp`（`Pandas_ScriptCommand_*`） | 哪些擴充有開 |
| 本服稱號／簽到 | `AGENTS.md` | 稱號指令語意、客戶端配合 |
| 掛機 | `自動練功系統.md`、`VIP系統.md` | autofarm 流程 |
| 線上（對照用） | [rAthena script_commands.txt (GitHub)](https://raw.githubusercontent.com/rathena/rathena/master/doc/script_commands.txt)、[rAthena Wiki – Scripting](https://github.com/rathena/rathena/wiki) | 與本機版本可能略有差異，**以本機為準** |

### 搜尋技巧

1. 在 `doc/script_commands.txt` 搜尋：`*<指令名>`（星號＋名稱），例如 `*getitem`、`*close2`。
2. 在 `script.cpp` 搜尋：`BUILDIN_DEF(getitem` 或 `BUILDIN_FUNC(getitem)`。
3. Pandas 專用：`doc/pandas_script_commands.txt` 或 `pandas.hpp` 的 `Pandas_ScriptCommand_`。

### `BUILDIN_DEF` 參數字母

| 字元 | 意義 |
|------|------|
| `i` | 整數 |
| `s` | 字串 |
| `r` | 可寫入變數參考 |
| `l` | 標籤 |
| `v` | 變數或值（彈性） |
| `?` | 可選一個參數 |
| `*` | 可重複／多個 |
| `""` | 無參數 |

例：`BUILDIN_DEF(getitem,"vi?")` → 值、整數、可選帳號 ID。

---

## 2. 變數範圍（Prefix／Postfix）

變數名 **不分大小寫**。由 **前綴（範圍＋壽命）** ＋ **名稱** ＋ **後綴（型別）** 組成。

### 2.1 前綴（Scope／Extent）

| 前綴 | 範圍 | 永久？ | 存放／說明 |
|------|------|--------|------------|
| （無） | 角色 | 永久 | `char_reg_num`／`char_reg_str` |
| `@` | 角色 | 暫存 | 登出／重啟消失；**高頻快取首選** |
| `$` | 全地圖伺服器 | 永久 | `mapreg` |
| `$@` | 全地圖伺服器 | 暫存 | 無 RID 的腳本常用 |
| `.` | 該 NPC（或 function 物件） | 暫存（reload／重啟清） | `getvariableofnpc` 可跨 NPC 讀 `.` |
| `.@` | **當前腳本作用域** | 暫存 | `callfunc`／`callsub` 會開新 scope；`return .@x` 回傳的是**值** |
| `'` | Instance 副本 | 隨副本 | `getinstancevar` |
| `#` | 帳號（該 char-server） | 永久 | `acc_reg_num`／`acc_reg_str` |
| `##` | 帳號（login-server 全域） | 永久 | 多 char-server 時跨服共享 |

### 2.2 後綴（型別）

| 後綴 | 型別 |
|------|------|
| （無） | 整數（僅整數，無小數） |
| `$` | 字串 |

### 2.3 範例對照

```
Mission0        // 永久角色整數
Mission0$       // 永久角色字串
@cache          // 暫存角色整數（高頻）
#VIP_Level      // 永久帳號
##CashPoints    // login 全域帳號（視設定）
$ServerEvent    // 永久全域
$@temp_list     // 暫存全域陣列常用
.npc_state      // NPC 變數（OnInit 初始化）
.@i / .@name$   // 區域變數（迴圈／臨時字串）
'instance_var   // 副本變數
```

未設定：整數視為 `0`，字串視為 `""`。設回預設可視為清除。

### 2.4 引擎內建常用角色變數

`Zeny`、`Hp`、`MaxHp`、`Sp`、`MaxSp`、`StatusPoint`、`SkillPoint`、`BaseLevel`、`JobLevel`、`BaseExp`、`JobExp`、`Weight`、`MaxWeight`、`Sex`、`Class`…  
完整列表見 `src/map/script_constants.hpp`。

### 2.5 陣列

多數變數可當陣列：`setarray .@a[0],1,2,3;`、`getarraysize(.@a)`、`cleararray`、`copyarray`、`deletearray`、`inarray`。

---

## 3. 腳本載入與 NPC 結構

### 3.1 載入鏈

`conf` → `npc/(pre-)re/scripts_main.conf` → `npc: 路徑`。本服自訂多在 `npc/scripts_custom.conf`。

註解：`//` 行尾；`/* … */` 區塊。

### 3.2 Top-level（Tab 分隔，文件寫成 `%TAB%`）

```
<地圖>,<x>,<y>,<面向>%TAB%script%TAB%<顯示名>{::<唯一名>}%TAB%<精靈ID>,{觸發範圍x,y}{
	// 可執行腳本
}

<地圖>,<x>,<y>,<面向>%TAB%shop%TAB%<名>%TAB%<精靈>,<道具ID>:<價>{,...}
<地圖>%TAB%mapflag%TAB%<flag>
<地圖>,<x>,<y>,...%TAB%monster%TAB%<名>%TAB%<mobid>,<數量>{,<delay1>,<delay2>,<事件>,...}
```

- 顯示名含 `#`：客戶端只顯示 `#` 前段（隱藏唯一碼）。
- `duplicate(來源NPC)` 可複製行為到新座標。
- `function` 腳本：`function	script	函數名	{ ... }`，用 `callfunc` 呼叫。

### 3.3 指令 vs 函數

- **指令**以 `;` 結尾；多數無回傳值用法。
- **函數**可放在表達式／`if` 條件（如 `countitem(501)`）。
- 勿把指令當函數亂用（堆疊錯亂）。

---

## 4. 流程控制

### 4.1 條件

```
if (.@n > 10) {
	mes "很多";
} else if (.@n > 0) {
	mes "一點";
} else
	mes "沒有";
```

單行可省略 `{}`。布林：`0`／`""` 為假。

運算子：`+ - * / %`、`== != < > <= >=`、`&& || !`、位元 `& | ^ ~`、字串用 `+` 串接。

### 4.2 迴圈

```
.@i = 0;
while (.@i < 10) {
	.@i++;
}

for (.@i = 0; .@i < 10; .@i++) {
	// ...
}
```

長迴圈建議 `freeloop(1);` … `freeloop(0);` 避免「script is taking too long」。

### 4.3 switch／goto／label

```
switch(select("A:B:C")) {
case 1: /* ... */ break;
case 2: /* ... */ break;
default: break;
}

LabelName:
	mes "到了";
	goto LabelName;   // 少用，易亂
```

標籤：`名稱:`，建議 ≤22 字元，`[A-Za-z0-9_]`。特殊事件標籤見第 10 章。

### 4.4 callfunc／callsub／return／getarg

```
callfunc "MyFunc", 1, "hi";
callsub L_Sub, 1;

function	script	MyFunc	{
	.@a = getarg(0);
	.@b$ = getarg(1, "default");
	return .@a + 1;   // 回傳值；.@ 不會當參考回傳
}

L_Sub:
	.@x = getarg(0);
	return;
```

- `callfunc`：字串函數名；新 scope。  
- `callsub`：同 NPC 內標籤；新 scope。  
- `getarg(索引{,預設})`。

---

## 5. 指令百科｜對話與選單

> 下列為本服常用＋完整參數；未列者請搜 `doc/script_commands.txt` 的 `*名稱`。

### `mes`

**語法：** `mes "<字串>"{,"<字串>"{,...}};`  
**簽名：** `s*`  
**作用：** 在對話框輸出一行或多行。  
**注意：** 之後必須有 `next`／`select`／`prompt`／`menu`／`close`／`close2`／`end` 之一，否則玩家卡住。  
**顏色：** `^FF0000紅字^000000`。多行：`mes "A","B","C";`。

### `next`

**語法：** `next;`  
**作用：** 顯示「下一步」，清頁繼續 `mes`。

### `clear`

**語法：** `clear;`  
**作用：** 清空當前對話內容（rAthena 官方）。Pandas 另有別名 `mesclear`（建議優先用 `clear`）。

### `close`

**語法：** `close;`  
**作用：** 顯示關閉鈕；玩家點了後**結束**腳本。  
**警告：** 若螢幕上**沒有**對話窗就 `close`，腳本可能永久掛起。

### `close2`

**語法：** `close2;`  
**作用：** 顯示關閉鈕；玩家關閉後腳本**繼續執行**（可 `warp`、重運算等），最後需 `end`／`return`。  
**本服慣例：** 長運算先 `close2`，再 `callfunc`，用 `dispbottom` 回報，**不要再 `close`**。

```
mes "處理中，請稍候…";
close2;
callfunc "moblist_normalize";
dispbottom "完成。";
end;
```

### `close3`

類似 `close`，並清 cutin。

### `end`

**語法：** `end;`  
**作用：** 立刻結束腳本（無需對話鈕）。無 `mes` 的邏輯腳本標準收尾。

### `menu`

**語法：** `menu "<文字>",<標籤>{,"<文字>",<標籤>,...};`  
**作用：** 選項對應跳轉標籤（舊式）。選後 `@menu` 為選項序號（1-based）。

### `select`／`prompt`

**語法：**

```
.@s = select("選項A:選項B:選項C");
.@s = prompt("A:B:C");
```

- 回傳選到的**序號**（1、2、3…）。  
- `select`：玩家關窗視為取消（行為依版本，寫腳本請處理）。  
- `prompt`：可關窗，回傳 `-1`（取消）等（見官方說明）。  
- 選項字串用 `:` 分隔（字串內若需冒號請查文件轉義慣例）。

### `input`

**語法：** `input(<變數>{,<min>{,<max>}});`  
**作用：** 請玩家輸入數字或字串（依變數型別）。可設上下限。

#### ⚠ `input` 與 `close2` 的順序（本服硬規則｜踩過坑）

本服客戶端（Ragexe 2025-07-16）**只吃這個順序**：

```
// ✅ GOOD
mes "請輸入道具編號：";
next;                   // 玩家按下一步
input .@id, 1, 999999;  // 彈輸入框
close2;                 // 輸入完成後才清對話狀態
mes "[NPC]";
mes "查詢結果…";
next;
switch(select("繼續查詢:離開")) { /* ... */ }
```

```
// ❌ BAD — close2 跑在 input 之前
mes "請輸入道具編號：";
next;
close2;                 // 先把視窗狀態清掉
input .@id, 1, 999999;  // 玩家輸入完，視窗狀態回不來
mes "結果…";            // 這個視窗會「沒有任何按鈕」
```

**症狀：** 輸入完之後的對話框只剩 `mes` 文字，**沒有 Next、沒有關閉鈕、選單也送不出去**，玩家只能重登或走遠離開 NPC。伺服器端不會噴任何 parse error，所以很容易誤判成源碼或封包問題。

**成因：** `close2` 會把玩家的對話狀態收掉；緊接著 `input` 又把玩家推進「等待輸入」狀態，輸入結束後客戶端已無法把後續 `mes`／`next`／`select` 綁回原本的對話視窗。

**記法：** `close2` 是**收尾**用的，永遠排在 `input` 後面；要在 `input` 前讓玩家「按一下」，用的是 `next`，不是 `close2`。

**其他 `close2` 用途不受影響**：扣券／發獎前先 `close2` 再改背包（避免客戶端刷新打掉按鈕）、長運算先 `close2` 再算再 `dispbottom`——這兩種都與 `input` 無關，照舊。

實例：`npc/custom/服飾抽獎.txt` 的 `S_Pick`（指定兌換）與 `S_Query`（查詢服飾）兩段就是踩這個坑修好的。

### `dispbottom`

**語法：** `dispbottom "<文字>"{,<顏色>{,<char_id>}};`  
**作用：** 聊天欄底部訊息（關窗後通知常用）。

### `npctalk`／`emotion`／`cutin`／`progressbar`／`waitingroom`

```
npctalk "哈囉"{,"NPC名",flag{,color}};
emotion e_swt{,目標};
cutin "檔名",位置;          // 位置 0~4 等見文件
progressbar "RRGGBB",秒數;
waitingroom "房間名",人數上限{,"事件"{,觸發人數{,zeny{,minlv{,maxlv}}}}};
```

---

## 6. 指令百科｜道具／金錢／負重

### `getitem`／`getitembound`／`getitem2`

```
getitem <道具ID|"Aegis名">,<數量>{,<帳號ID>};
getitembound <道具ID>,<數量>,<綁定類型>{,<帳號ID>};
getitem2 <ID>,<數量>,<鑑定>,<精煉>,<屬性>,<卡1>,<卡2>,<卡3>,<卡4>{,<帳號ID>};
```

綁定類型常見：`Bound_Account`／`Bound_Guild`／`Bound_Party`／`Bound_Char`（以 `script_constants.hpp` 為準）。

### `delitem`／`delitem2`／`countitem`／`checkweight`

```
delitem <ID>,<數量>{,<帳號ID>};
countitem(<ID>{,<帳號ID>});          // 回傳數量
checkweight(<ID>,<數量>{,<ID>,<數量>,...});  // 負重與空格是否同時夠（可多組 id,數量 成對）
```

刪除前建議先 `countitem`／`checkweight`，避免扣失敗。**一次要發 2 種（含）以上道具**時，必須用**同一個** `checkweight` 帶齊所有 `id,數量` 做合併檢查，通過後再 `getitem`；不可每件分開 `checkweight` 再連續發（背包只剩 1 格時易第 1 件成功、第 2 件失敗）。檢查失敗則整筆不發、不寫已領／完成旗標。詳見 `.cursor/rules/npc-script-selfcheck.mdc`。

### `rentitem`／`makeitem`／倉庫

```
rentitem <ID>,<秒數>{,<account_id>};
openstorage;
guildopenstorage();
```

### 金錢

直接改 `Zeny`（注意上下限與作弊檢查）：`Zeny += 1000;`／`Zeny -= 500;`。

---

## 7. 指令百科｜變數與陣列

```
set <變數>,<運算式>{,<char_id>};
setd "<變數名字串>",<值>{,<char_id>};
getd("<變數名字串>");                 // 動態名稱

setarray .@a[0],1,2,3;
getarraysize(.@a);
cleararray .@a[0],0,10;
copyarray .@dst[0],.@src[0],n;
deletearray .@a[0]{,數量};
inarray(.@a, 值);
getelementofarray(.@a, 索引);
getvariableofnpc(.var,"NPC名");
```

`setd`／`getd`：動態組變數名（如 `"Mission"+.@i`）。Pandas 對 `getd`／`setd` 有崩潰修復開關。

---

## 8. 指令百科｜玩家狀態／移動／視角

```
warp "<地圖>",<x>,<y>{,<char_id>};
areawarp "<from>",x1,y1,x2,y2,"<to>",x3,y3{,x4,y4};
warpparty "<to>",x,y,<party_id>{,"<from>",rx,ry};
warpguild "<地圖>",x,y,<guild_id>;
savepoint "<地圖>",x,y{,{rx,ry,}<char_id>};

percentheal <hp%>,<sp%>{,<char_id>};   // 百分比
heal <hp>,<sp>{,<char_id>};            // 絕對值

sc_start <SC_類型>,<毫秒>,<val1>{,<rate>,<flag>{,<GID>}};
sc_start2 / sc_start4                  // 多 val
sc_end <SC_類型>{,<GID>};

viewpoint <action>,<x>,<y>,<點編號>,<顏色>{,<CharID>};
// action: 1=標記 2=刪除等（見文件）

getmapxy(.@map$,.@x,.@y{,類型,"搜尋值"});
getcharid(<type>{,"角色名"});   // 0=帳號 1=角色 2=隊伍 3=公會 …
strcharinfo(<type>{,<char_id>}); // 0=名 1=隊伍名 2=公會名 3=地圖 …
readparam(<參數>{,"角色名"});
setlook <類型>,<值>{,<char_id>};
jobchange <JobID>{,上線選項…};
```

`SC_*` 列表：`status.hpp`／`script_constants.hpp`。

---

## 9. 指令百科｜地圖／單位／魔物

### 公告

```
announce "<文字>",<flag>{,字色{,字型{,大小{,對齊{,Y{,char_id}}}}}};
mapannounce "<地圖>","<文字>",<flag>{,...};
```

常用 flag：`bc_all`、`bc_map`、`bc_self`、`bc_blue`、`bc_yellow`…（可 `|` 組合）。

### 刷怪／清怪

```
// Top-level 或腳本內：
monster "<地圖>",x,y,"顯示名",<mobid>,<數量>{,"NPC::OnLabel",size,ai};
areamonster "<地圖>",x1,y1,x2,y2,"名",mobid,數量{,"事件",size,ai};
boss_monster ...;   // 可被凸面鏡偵測
killmonster "<地圖>","事件標籤"{,type};
```

死亡事件標籤必須 `On` 開頭，格式 `"NPC唯一名::OnSomething"`。

### 魔物資訊

```
getmonsterinfo(<mobID>,<type>);  // 名稱、LV、HP、經驗等，type 見文件／常數
getmobdrops(<mobID>);            // 填入暫存全域陣列（注意清陣列）
```

### 單位資料

```
getunitdata <GID>,.@arr;
setunitdata <GID>,<參數>,<值>;
// 參數常數 UMOB_* / UPC_* / UNPC_* 見 script_constants.hpp
```

### NPC 顯隱／事件

```
enablenpc {"名稱"};
disablenpc {"名稱"};
hideonnpc / hideoffnpc {"名稱"};
donpcevent "NPC::OnLabel";   // 不附 RID
doevent "NPC::OnLabel";      // 附當前 RID
```

### `duplicate`（腳本指令版，簽名以本機文件為準）

用於動態複製 NPC；另有 top-level `duplicate(來源)` 寫法。Pandas 另有 `copynpc`。

---

## 10. 事件標籤（Special Labels）

在 NPC 腳本內定義；**無需玩家點 NPC** 也可被引擎觸發。多數**無 RID**（不能直接用角色變數），需時 `attachrid`。

| 標籤 | 時機 |
|------|------|
| `OnInit:` | 腳本載入完成（含 `@reloadscript`） |
| `OnInterIfInit:`／`OnInterIfInitOnce:` | map 連上 char |
| `OnTouch:`／`OnTouch_:`／`OnTouchNPC:` | 走進觸發範圍 |
| `OnPCLoginEvent:`／`OnPCLogoutEvent:` | 登入／登出 |
| `OnPCBaseLvUpEvent:`／`OnPCJobLvUpEvent:` | 升等 |
| `OnPCDieEvent:` | 死亡（`killerrid`） |
| `OnPCKillEvent:` | 殺玩家（`killedrid`） |
| `OnNPCKillEvent:` | 殺怪（無專屬死亡標籤時；`killedrid`＝mob class，`killedgid`＝GID） |
| `OnPCLoadMapEvent:` | 進有 `loadevent` mapflag 的圖 |
| `OnWhisperGlobal:` | 密語 NPC（`@whispervar0$`…） |
| `OnClockHHMM:`／`OnMinuteMM:`／`OnHourHH:`／`OnWeekdayHHMM:`／`OnDayMMDD:` | 伺服器時鐘 |
| `OnAgitStart/End/Init`（及 2／3） | WoE |
| `OnInstanceInit:`／`OnInstanceDestroy:` | 副本建立／銷毀 |
| `OnTimer<毫秒>:`／`OnTimerQuit:` | `initnpctimer` 系列 |
| `OnBuyItem:`／`OnSellItem:` | 商店 |
| `On<label>:` | 自訂；給 monster 死亡事件等 |

**效能警告：** `OnNPCKillEvent`／`OnPCLoadMapEvent` 極高頻 → **禁止每擊都 `query_sql`**。

### Timer

```
initnpctimer{,"NPC名"{,attach}};
stopnpctimer{,"NPC名"{,detach}};
setnpctimer <tick>{,"NPC名"};
getnpctimer(<type>{,"NPC名"});
addtimer <毫秒>,"NPC::OnLabel";
deltimer "NPC::OnLabel";
sleep <毫秒>;    // 不佔 RID 也可
sleep2 <毫秒>;   // 需 RID；暫停期間玩家關聯
```

`@reloadscript` 後舊 timer 可能 **mismatch**（見第 14 章）。

---

## 11. 指令百科｜戰鬥／技能／加成

```
skill <技能ID>,<等級>{,flag};      // 永久給技等（見文件 flag）
addtoskill <技能ID>,<等級>{,flag};
getskilllv(<技能ID>);

bonus <類型>,<val>;                 // 裝備／道具腳本常用
bonus2 / bonus3 / bonus4 / bonus5
autobonus / autobonus2 / autobonus3

unitwalk <GID>,x,y{,"事件"};
unitattack <GID>,<目標ID>{,action};
unittalk <GID>,"文字"{,flag};
unitwarp <GID>,"地圖",x,y;
unitkill <GID>;
unitskilluseid <GID>,技能,等級{,目標,...};
unitskillusepos <GID>,技能,等級,x,y{,...};
```

技能 ID 可用常數（如 `AL_HEAL`）或數字；自創技見 `自創技能.md`。

---

## 12. SQL

```
query_sql("SQL字串"{, .@col1{, .@col2{, ...}}});
query_logsql("...");   // 打 log DB
escape_sql(<值>);      // 防注入，組字串必用
```

- **回傳：** 影響列數／查詢列數（見文件）。SELECT 結果填入後方陣列變數。  
- **本服：** 字串**禁止換行**；用字串串接：`"... WHERE id="+.@id`。  
- Pandas：`query_sql_async`／`query_logsql_async`（非同步；用法見 `pandas_script_commands.txt`）。

```
// ❌ 致命
query_sql("UPDATE t SET a=1
WHERE id="+.@id);

// ✅
query_sql("UPDATE t SET a=1 WHERE id="+.@id);
query_sql("SELECT `name` FROM `char` WHERE `char_id`="+.@cid, .@name$);
```

---

## 13. 實例副本（Instance）

```
.@id = instance_create("<副本名>"{,模式{,擁有者ID}});
instance_enter("<副本名>"{,x,y,char_id,instance_id});
instance_destroy {<id>};
instance_mapname("<原圖名>"{,<id>});
instance_npcname("<NPC名>"{,<id>});
instance_id({模式});
instance_warpall "<圖>",x,y{,<id>{,flag}};
instance_announce <id>,"文字",flag{,...};
```

副本變數用 `'` 前綴。Pandas：`instance_users(<實例ID>)`。

細節依 `db/.../instance_db.yml` 與官方 Instance 文件。

---

## 14. GM／atcmd／除錯

```
bindatcmd "<指令>","NPC::OnLabel"{,atcmd等級,charcmd等級};
unbindatcmd "<指令>";
atcommand "<含@指令>";
useatcmd "<指令>";

debugmes "只在 map console";
logmes "寫 log";
errormes "錯誤";
```

玩家打 `@指令` → 觸發對應 `OnLabel`（RID 附上）。

---

## 15. Pandas 專用（單獨標出）

> 完整說明：`doc/pandas_script_commands.txt`（Big5）。開關：`src/config/pandas.hpp`。  
> 下列為本服最常用；其餘（庫存 idx、光環、戰鬥記錄、bonus_script…）請查該文件或 `BUILDIN_DEF`。

### 15.1 稱號（本服已接客戶端 titletable）

需 PACKETVER ≥ 20150513（本服 OK）。細節與成就隱藏 ID：`AGENTS.md`。

| 指令 | 語法 | 回傳 | 說明 |
|------|------|------|------|
| `setchartitle` | `setchartitle <稱號ID>{,<角色編號>};` | 1/0 | 設定**當前顯示**；`>0` 同時寫入擁有清單 |
| `getchartitle` | `getchartitle {<角色編號>};` | ID／0／-1 | 當前顯示；失敗 -1 |
| `haschartitle` | `haschartitle <稱號ID>{,<角色編號>};` | 1/0 | 是否**已擁有** |
| `gainchartitle` | `gainchartitle <稱號ID>{,<角色編號>};` | 1/0 | 只授予擁有，**不改**頭上顯示 |

```
gainchartitle 1010;
setchartitle 1010;
if (haschartitle(1010)) mes "你已是裂界見證者";
```

簽名：`setchartitle/haschartitle/gainchartitle` → `"i?"`；`getchartitle` → `"?"`。

### 15.2 自動掛機（`Pandas_AutoFarming_System`）

| 指令 | 語法 | 回傳 |
|------|------|------|
| `autofarm_start` | `autofarm_start(<char_id>);` | 1/0 |
| `autofarm_stop` | `autofarm_stop(<char_id>);` | 1（冪等） |
| `autofarm_reload` | `autofarm_reload(<char_id>);` | 1/0（autofarm 或 autoassist 進行中） |
| `autofarm_stop_all` | `autofarm_stop_all;` | 1 |
| `autofarm_remaintime` | `autofarm_remaintime(<char_id>);` | 剩餘秒；-1=不限 |
| `autofarm_addtime` | `autofarm_addtime(<秒>,<char_id>);` | 1/0 |
| `autoassist_start`／`stop` | 同理 | 見 `script.cpp` |

實務選單在 `npc/custom/vip_autofarm.txt`；流程務必 `close2` → 再 start／normalize。

### 15.3 其他常用 Pandas 指令（摘要）

| 指令 | 摘要 |
|------|------|
| `mesclear` | 清空對話（等同 `clear`，建議用官方 `clear`） |
| `unitexists` | `unitexists(<GID>{,<必須存活>});` |
| `script4each`／`script4eachmob`／`script4eachnpc` | 對範圍內單位執行小腳本 |
| `messagecolor` | 彩色訊息 |
| `copynpc` | 動態複製 NPC |
| `getcharmac` | 取 MAC（帳號／角色／名） |
| `getsameipinfo` | 同 IP 資訊 |
| `processhalt`／`settrigger` | 事件中斷／觸發行為 |
| `cap` | 數值限制在 min～max |
| `openbank` | 開個人銀行 UI |
| `setheaddir`／`setbodydir` | 頭／身體朝向 |
| `instance_users` | 副本內玩家數 |
| `storagegetitem` | 直接塞倉庫 |
| `npcexists` | NPC 是否存在 |
| `getinventoryinfo`／`setinventoryinfo` | 依背包索引讀寫 |
| `battleignore` | 戰鬥忽略 |
| `logout` | 踢下線 |
| `aura`／`unitaura` | 光環 |
| `bonus_script*` | 動態 bonus 腳本管理 |
| `sleep3` | Pandas 休止毫秒 |
| `boss_monster` | 加強版 Boss 刷怪 |
| `getskillinfo` | 查技能資料 |
| `getmapspawns`／`getmobspawns` | 刷怪點資訊 |
| `announce` | Pandas 強化版公告參數 |
| `query_sql_async` | 非同步 SQL |

稱號以外完整參數請直接翻 `doc/pandas_script_commands.txt`（搜 `*指令名`）。

### 15.4 推塔競技模式（`Pandas_FreeRO_Arena_Mode`，2026-10-08 新增）

> ⚠ **src 已寫、尚未編譯**（主人同意後才跑 `.\安全編譯.ps1`）。編譯前腳本用到這些指令會 `parse error`。  
> 用途：推塔場內「公平起跑」。數值**只在記憶體**，不寫 `sd->status`、不動技能表 → 自動存檔／下線存檔都不會把場內等級寫回 DB。設計見 `推塔模式企劃.md`。

| 指令 | 語法 | 回傳 |
|------|------|------|
| `arenamode_start` | `arenamode_start {<char_id>};` | 1＝成功；0＝已在模式中／找不到角色 |
| `arenamode_set` | `arenamode_set <ARENAMODE_*>,<值>{,<char_id>};` | 1／0（不在模式、類型不支援、職業無效） |
| `arenamode_get` | `arenamode_get(<ARENAMODE_*>{,<char_id>})` | `ARENAMODE_ACTIVE` 回 1／0；其他類型不在模式時回 -1 |
| `arenamode_skill` | `arenamode_skill <技能ID或"技能名">,<等級>{,<char_id>};` | 1／0；等級 0＝移除；上限 `ARENA_MODE_SKILL_MAX`（32）招 |
| `arenamode_clearskill` | `arenamode_clearskill {<char_id>};` | 1／0 |
| `arenamode_end` | `arenamode_end {<char_id>};` | 1＝成功；0＝本來就不在模式 |
| `arenamode_hotkey` | `arenamode_hotkey <格號>,<技能ID或"技能名">{,<等級>{,<char_id>}};` | 1／0；技能 0＝清空該格；等級省略／0＝用白名單等級（不在白名單又沒給等級→0） |
| `arenamode_autohotkey` | `arenamode_autohotkey {<起始格>{,<格數>{,<char_id>}}};` | 放上去的招數；-1＝不在模式。清空該範圍後依白名單順序重排；省略或 -1＝沿用 `ARENAMODE_HOTKEYSTART`／`HOTKEYCOUNT` |

`BUILDIN_DEF`：`arenamode_start`／`clearskill`／`end` → `"?"`；`set` → `"ii?"`；`get` → `"i?"`；`skill` → `"vi?"`；`hotkey` → `"iv??"`；`autohotkey` → `"???"`。

**`ARENAMODE_*` 常數**

| 常數 | 意義 | 範圍（超出自動夾住） | 進場預設 |
|---|---|---|---|
| `ARENAMODE_ACTIVE` | 是否在競技模式（只能 get） | 0／1 | 1 |
| `ARENAMODE_LEVEL` | 場內等級：MaxHP／SP 查表、HIT／FLEE、`status_get_lv`（技能公式、頭上等級） | 1～99 | 1 |
| `ARENAMODE_JOB` | HP／SP 表與 ASPD 底數改用哪個職業（`Job_*` 常數）；0＝自己職業 | 0 或有效職業 | 0 |
| `ARENAMODE_STR`～`ARENAMODE_LUK` | 取代「自己配點」的六維（職業加成不算；裝備／卡片／SC 照算） | 1～255 | 1 |
| `ARENAMODE_HPRATE`／`ARENAMODE_SPRATE` | HP／SP 倍率%（取代轉生 ×1.25、跆拳 ×3） | 1～1000 | 100 |
| `ARENAMODE_SKILLCOUNT` | 白名單招數（只能 get） | — | 0 |
| `ARENAMODE_HOTKEYSTART` | 自動放格起點（`arenamode_skill` 新增技能時放進此範圍第一個空格） | 0～`MAX_HOTKEYS_DB`-1 | 0（第 1 頁第 1 列第 1 格） |
| `ARENAMODE_HOTKEYCOUNT` | 自動放格範圍格數；0＝不自動放 | 0～`MAX_HOTKEYS_DB` | 9（第 1 列整列） |

**快捷列格號**（`PACKETVER 20250716`：`MAX_HOTKEYS`＝38、`MAX_HOTKEYS_DB`＝76，兩頁）

| 格號 | 位置 |
|---|---|
| 0～8／9～17／18～26／27～35 | 第 1 頁第 1～4 列（每列 9 格，對應 F1～F9） |
| 36～37 | 第 1 頁兩格快捷欄 |
| 38～75 | 第 2 頁（同上排法，＋38） |

**場內快捷列＝只給客戶端看的另一份**：進場時是空的；`arenamode_skill` 新增技能會自動放上第 1 列（可用 `ARENAMODE_HOTKEYSTART／COUNT` 改範圍）；改技能等級會同步格內等級、移除技能會清掉該格。玩家在場內拖曳／切換列只改這一份。**原本的快捷列（`sd->status.hotkeys`，存檔用）全程不動**，出場自動送回原本的快捷列；斷線、當機時存檔也只會寫原本那份。原生 `sethotkey`／`gethotkey` 仍讀寫**原本**的快捷列（場內畫面不會變），場內請用 `arenamode_hotkey`。

**模式中自動生效（不用腳本處理）**

- 不算：原本配點、職業加成、超初 +10、**所有不在白名單的技能（含被動）**、VIP 常駐加成、寵物、護身符、變身卷軸（39308／39309 狀態保留但加成歸零，**不必 `sc_end`**）、bonus_script（料理等；計時照跑）、**`OnPCStatCalcEvent`**（天賦／星盤／悟靈士）。
- 照算：場內穿的裝備／卡片、`sc_start` 給的狀態、白名單技能（含被動）。
- 擋：點能力（狀態視窗 +）、點技能、裝備切換（equip switch）、自動練功／自動輔助（進場時若在掛機會自動停）。
- 顯示：狀態視窗六維底數＝場內值、能力點／技能點顯示 0、技能視窗只列白名單（＋基本技能）、快捷列顯示場內那份。**Base Lv 仍顯示真等級**（假等級待主人決定）。**外觀與名字不變**（`ARENAMODE_JOB` 只換 HP／SP 表與 ASPD 底數，不送換職業封包）。
- 職業限制：本服一／二轉自創技（9519～9565）的「職業限定」在模式中**不檢查**（白名單就能用）；但 status.cpp／battle.cpp 裡**被動自創技仍有職業判斷**，非該職業時無效 → 英雄組先別放 `FR_*` 被動。
- 登出／斷線：`OnPCLogoutEvent` **之後**自動 `arenamode_end`（還原 HP／SP、重算真實能力），再存檔。

**注意**

- `NV_BASIC` 不在白名單時照真實等級（坐下／交易需要）。場內道具若用 `bonus skill`／`skill` 給技能，**也要加進白名單**才會生效。
- 場內 buff 請用 `sc_start`，不要用 `bonus_script`（模式中不生效）。
- 換地圖**不會**自動結束；離場流程務必 `arenamode_end`。
- 每次 `arenamode_set`／`arenamode_skill` 都會重算一次能力；升級時一次改多項沒關係（每場人數少），但不要放在每秒迴圈裡。

```c
// 進場（範例；名稱、數值待定）
arenamode_start;
arenamode_set ARENAMODE_JOB, Job_Knight;
arenamode_set ARENAMODE_HPRATE, 300;
arenamode_set ARENAMODE_STR, 20;
arenamode_set ARENAMODE_AGI, 10;
arenamode_set ARENAMODE_VIT, 15;
arenamode_skill "SM_BASH", 1;        // 自動放到格 0
arenamode_skill "SM_PROVOKE", 1;     // 自動放到格 1
arenamode_hotkey 8, "SM_BASH";       // 手動再放一份到第 1 列最後一格（等級跟白名單）
percentheal 100, 100;

// 升級
arenamode_set ARENAMODE_LEVEL, arenamode_get(ARENAMODE_LEVEL) + 1;

// 出場
arenamode_end;
```

---

## 16. 常用數學／字串／雜項

```
rand(<n>);           // 0 .. n-1
rand(<a>,<b>);       // a .. b
min(...) / max(...)
pow(<a>,<b>) / sqrt(<n>)
gettimetick(<type>) / gettime(<type>)
getstrlen("<s>")
compare("<a>","<b>") // 子字串？
sprintf(<fmt>, ...)
md5("<s>")
escape_sql(...)
freeloop({開關})
attachrid(<帳號ID>{,force}) / detachrid / playerattached()
```

---

## 17. 常見坑（本服血淚）

| 症狀 | 原因 | 解法 |
|------|------|------|
| `mes`／`select` 亂碼 | UTF-8 覆寫 Big5 | 備份後 Latin1 1:1 或 CP950 存回 |
| `Function not found! [xxx]` | 檔案 parse 失敗，後面 function 沒掛上 | 查 map-server：`Unexpected newline`／parse |
| `Unexpected newline at string` | `query_sql`／字串跨行 | 改單行 |
| 點 NPC 沒按鈕／卡住 | `mes` 後沒 `next/close/select` | 補收尾 |
| 長運算卡死對話 | 視窗開著狂算 | `close2` → 算 → `dispbottom` |
| **輸入完對話框沒按鈕／沒關閉鈕** | `close2` 寫在 `input` **前面** | 改成 `mes`→`next`→`input`→`close2`（見 §5 `input`） |
| `close` 後腳本掛起 | 無視窗卻 `close` | 改 `end` 或先確保有 `mes` |
| 拆字串後迴圈一次都沒跑（如天賦 NOLINK） | `.@c = explode(...)`：`explode` **沒有回傳值**（只寫入陣列），`.@c` 拿不到數量（實測為 0） | 先 `explode(.@arr$, .@s$, "#");` 再 `.@c = getarraysize(.@arr$);` |
| `@reloadscript` 後 timer 錯亂 | 舊 timer 指向已卸載 NPC | `stopnpctimer`／重設；必要時玩家重登 |
| 正式服沒變、測服有 | 只改了 Pandas | 主人下令後再同步開服（`prod-partial-sync.mdc`）＋主控台逐檔 `@reloadnpcfile`（正式禁全域 `@reloadscript`） |
| `infinity loop !` 腳本中途停 | 單次執行跳轉超過 2048 | 迴圈段 `freeloop(1)`、結束還原；計時器先 `initnpctimer` 再跑主邏輯 |
| 中文全變「�」 | Big5 檔被 UTF-8 工具存檔 | 從備份／正式同版位元組還原，改用 bytes 方式編輯 |
| OnNPCKill  Lag | 每擊 SQL | 改記憶體變數／批次 |
| 翻譯後腳本壞掉 | 翻了函數／標籤名 | 只翻對話字串 |
| `select` 用中文冒號 | 全形 `：` | 選項分隔必須半形 `:` |
| `min`／`max` 結果莫名變小／變大（如天賦技能格永遠 Lv1） | 參數直接放**陣列元素**或 `getvariableofnpc(...)` 時，引擎（`BUILDIN_FUNC(minmax)`）把它當陣列，從該索引**一路取到陣列尾** | 先存到暫存變數再比，或改用 `if` 夾值；`.@a[.@i] + 0` 這類運算式不受影響 |

---

## 18. 最小範例（本服風格）

```
prontera,150,150,4	script	示範NPC	4_F_KAFRA1,{
	mes "[示範]";
	mes "你好，"+strcharinfo(0)+"。";
	next;
	switch(select("領蘋果:查數量:離開")) {
	case 1:
		if (!checkweight(512,1)) {
			mes "負重不足。";
			close;
		}
		getitem 512,1;
		mes "給你一顆蘋果。";
		close;
	case 2:
		mes "你有 "+countitem(512)+" 顆蘋果。";
		close;
	case 3:
		close;
	}
	end;

OnInit:
	waitingroom "示範",0;
	end;
}
```

編碼提醒：實際檔案若含中文，請以 **Big5** 保存。

---

## 19. 改檔檢查清單

1. 已讀本檔＋不確定參數時查 `doc/script_commands.txt` 的 `*指令`  
2. 編碼／只翻對話字串  
3. `query_sql` 單行；`mes` 有收尾；長運算用 `close2`  
3-1. 有 `input` 的段落：確認順序是 `mes`→`next`→`input`→`close2`，**`close2` 不在 `input` 前**  
4. 新檔註冊 `scripts_custom.conf`  
5. 驗編碼（無 `EF BF BD`／BOM、CRLF 不變）→ 測服 `@reloadnpcfile <檔>`（或 `@reloadscript`）；看 map-server 無 parse 錯  
6. 寫 `record.md`；自創內容同步 `自創.md` 等  
7. **未**擅自編譯／部署開服／發布客戶端  

---

## 20. 相關文件與 Cursor 資源

| 資源 | 說明 |
|------|------|
| `.cursor/rules/npc-script.mdc` | 總則（編碼／繁體化／熱載；寫腳本前必讀本檔） |
| `.cursor/rules/npc-script-syntax.mdc` | query_sql／close2／input／parse |
| `.cursor/rules/npc-script-encoding.mdc`／`npc-scripts.mdc` | **DEPRECATED stub** → 指向 `npc-script.mdc` |
| `.cursor/skills/npc-script-edit/SKILL.md` | 實作流程 skill |
| `規則.md`／`AGENTS.md` | 總規範 |
| `自動練功系統.md`／`VIP系統.md` | 掛機 |
| `GM指令清單.md` | GM |

---

*本手冊為本服常用＋完整參數精選；rAthena／Pandas 指令總數極多（本機 `BUILDIN_DEF` 約 670+，Pandas 文件約 120+ 條）。缺漏時以 `doc/script_commands.txt`／`doc/pandas_script_commands.txt`／`script.cpp` 為最終權威。*
