---
trigger: always_on
description: 資料庫（ragnarok）操作安全：測服(3308)與正式(3306)是分開的、預設唯讀、帳密與玩家密碼保密、中文角色名查詢方式
source: .cursor/rules/database-safety.mdc
---

# 資料庫安全

- **測服（Pandas）連 `127.0.0.1:3308`、正式（開服）連 `127.0.0.1:3306`，庫名都叫 `ragnarok`，但是兩個分開的 MySQL 實例（2026-11-03 更正，不是共用）**：測服寫入不會影響正式玩家；正式庫（3306）的任何寫入仍須主人同意。
- **預設只做 `SELECT`**。`INSERT`／`UPDATE`／`DELETE`／`ALTER`／補發道具／改點數，必須先向主人說明內容與影響並取得同意；寫入前先 `SELECT` 備份受影響的列（存到 `backup\`），寫入後再查一次驗證，並寫 `record.md`。
- 補償、發獎優先用遊戲內機制（RODEX、NPC、主控台），不要直接改 `inventory`／`storage` 等表。

## 帳密保密

- **禁止**把資料庫帳號密碼寫進任何檔案、腳本、`record.md`、對話輸出或 commit。
- 查詢優先用 `tools\db.py`（讀 `開服\conf\inter_athena.conf` 的 `map_server_*`，以環境變數 `MYSQL_PWD` 傳給 `mysql.exe`，輸出會遮蔽帳密）：`python tools\db.py "SELECT ..."` 或 `python tools\db.py 查詢.sql`。
- 自寫臨時腳本時同樣從 conf 讀、用 `MYSQL_PWD` 傳、用完清除環境變數並刪腳本。讀 conf 要跳過 `//` 註解行、注意 `import:` 覆寫檔（目前 `conf/import/inter_conf.txt` 沒覆寫帳密）。
- **玩家密碼（`login.user_pass`）目前是明碼**：不要 `SELECT` 這個欄位、不要貼到對話；主人真的要看，請他自己用 phpMyAdmin。

## 中文角色名查詢

- 角色名存成 UTF-8；PowerShell 直接把中文塞進命令列常因代碼頁變成亂碼而**查不到**。
- 做法：把 SQL 寫成 UTF-8 檔再給 `tools\db.py`，或用 `WHERE name = UNHEX('<UTF-8 十六進位>')`／Python 參數化查詢；查不到時再試 CP950 位元組（舊資料）。

## 大量匯出

用 `--single-transaction --quick`、低優先權、分段，避免鎖表影響線上玩家（範例：`D:\RO_DB_backup\scripts\dump.ps1`）。
