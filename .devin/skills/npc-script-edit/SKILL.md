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

規則：`.cursor/rules/npc-script.mdc`（必讀語法檔）、`npc-script-encoding.mdc`、`npc-script-syntax.mdc`、`npc-scripts.mdc`。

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
| NPC 顯示名稱 | 顏色碼 `^RRGGBB` |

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
4. 正式也壞／主人下令同步 → 依 `.cursor/rules/prod-partial-sync.mdc`（備份、MD5 三方比對、位元組複製；`開服\npc\scripts_custom.conf` 只能逐行改）→ 依 `prod-hot-reload.mdc` 用主控台 `@reloadnpcfile`；**正式禁止全域 `@reloadscript`**（會重置綿綿島、副本、道館、活動計時器）；勿自動部署整包
5. 寫 `record.md`；相關功能 md 有變則同步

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

## 6. 勿重複做的事

- 客戶端 patch／webdata 發布 → 既有 `client-patch-update`／`publish-only-on-request`
- 關服編譯部署 → `compile-deploy`（須主人下令）
