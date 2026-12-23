---
trigger: glob
glob: npc/**/*.txt
description: NPC 官方語法：單行 query_sql、mes 後 next/close2、parse fail 排查；勿自創寫法
source: .cursor/rules/npc-script-syntax.mdc
---

# NPC 腳本語法（官方 only）

寫／改腳本前先讀根目錄 **`NPC語法.md`**。完整清單以 `doc/script_commands.txt`／`doc/pandas_script_commands.txt` 為準，**禁止自創寫法**。

## 1. `query_sql` 字串必須單行

多行字串 → `Unexpected newline at string` → **整檔 parse 失敗** → 後段 `function` 全未註冊。

症狀常像「掛機壞了／源碼死鎖」：`Function not found! [autofarm_toggle]`。

```
// ❌ BAD — 字串內換行
query_sql("UPDATE ... SET vip_expire = NULL
WHERE account_id = "+... );

// ✅ GOOD — 整段 SQL 在同一行
query_sql("UPDATE ... SET vip_expire = NULL WHERE account_id = "+... );
```

引號、括號也要齊：`NULL");` 不可少結尾 `"`。

## 2. 對話視窗必須正確收尾

`mes` 之後必須接 `next`／`select`／`close`／`close2`／`end` 之一。

長運算（如掃 mob 1001–3999）**不可在對話開著時跑**：

```
// ❌ BAD — 視窗還開著就狂算／無視窗再 close
mes "...";
// 重運算...
close;

// ✅ GOOD — close2 關窗 → 再算 → dispbottom 回報（勿再 close）
mes "處理中…";
close2;
callfunc "moblist_normalize";
dispbottom "完成。";
end;   // 或 return（視 function／script 上下文）
```

## 2-1. `input` 與 `close2` 的順序（硬規則）

本服客戶端只吃 **`mes` → `next` → `input` → `close2`**。`close2` **絕不可**寫在 `input` 之前。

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

**症狀：** 輸入完後對話框只有 `mes` 文字，**無 Next／無關閉鈕／`select` 送不出**，玩家只能重登。**伺服器不會有 parse error**，勿誤判成源碼／封包問題。

`close2` 的其他用途（扣券發獎前關窗、長運算前關窗再 `dispbottom`）不受影響。

案例：`npc/custom/服飾抽獎.txt` 的 `S_Pick`／`S_Query`。詳見 `NPC語法.md` §5 `input`。

## 3. Parse fail 優先查腳本，勿先猜源碼

1. 看 **map-server log** 有無 `parse`／`Unexpected newline`／`Function not found`
2. 修好後測服 `@reloadnpcfile <檔>`（或 `@reloadscript`）；正式也壞且主人下令 → 依 `prod-partial-sync.mdc` 同步該檔 → 依 `prod-hot-reload.mdc` 主控台 `@reloadnpcfile`（**正式禁止全域 `@reloadscript`**；勿重複部署整套）
3. 純腳本問題：**不關服、不編譯**

## 4. 介紹獎勵（一句）

機器序號綁定**已作廢**；防刷靠 IP／MAC／達標門檻等，勿再加序號查詢。

客戶端更新／部署規則見既有 `client-patch-update`／`publish-only-on-request`／`compile-deploy`，此處不重複。
