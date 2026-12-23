---
trigger: glob
glob: npc/**/*.txt
description: NPC 腳本 Big5 編碼；禁止 UTF-8 整檔覆寫中文 mes/select（亂碼）
source: .cursor/rules/npc-script-encoding.mdc
---

# NPC 腳本編碼（Big5）

本服中文 NPC（尤其 `npc/custom/*.txt`、`vip_autofarm.txt`）多為 **Big5**，不是 UTF-8。

## 禁止

- 用 UTF-8／「另存新檔」**整檔覆寫**含中文的 `.txt`
- 用會自動轉碼的編輯器直接存檔蓋掉原檔

→ 客戶端 `mes`／`select` 會變**亂碼**。

## 正確做法

1. **改前備份**（`.bak` 或日期後綴）
2. 優先：**只改純 ASCII 行**（標籤、英文指令、數字），避開中文 bytes
3. 必須改中文時：用 **Latin1／ISO-8859-1 1:1 讀寫 bytes**（與客戶端 lub 同思路），或確認編輯器以 **Big5（CP950）** 開啟並以 Big5 存回
4. **存檔後立刻驗證**：無 `EF BF BD`（�）、無 UTF-8 BOM、CRLF 未變成 LF、CP950 可正常解碼；不符就從備份還原（驗證指令見 `encoding-and-file-ops.mdc`）
5. 改完遊戲內確認對話／選項中文正常

> **注意**：Cursor 的 StrReplace／Write 等工具以 UTF-8 讀寫，直接拿來改 Big5 檔就會毀掉中文（`攻城掠地.txt` 已發生 5 次）。例外：`npc/scripts_custom.conf` 本身是 UTF-8。

```powershell
# 安全改含中文 NPC（示例）
$path = "C:\Users\adi\Desktop\Pandas-1.2.4\npc\custom\vip_autofarm.txt"
Copy-Item $path "$path.bak_$(Get-Date -Format 'yyyyMMdd_HHmmss')"
$latin1 = [System.Text.Encoding]::GetEncoding("ISO-8859-1")
$bytes = [System.IO.File]::ReadAllBytes($path)
$text = $latin1.GetString($bytes)
# 只替換確定的 ASCII 片段，或用 CP950 編好字串再嵌回
[System.IO.File]::WriteAllBytes($path, $latin1.GetBytes($text))
```

## 與客戶端 lub 的差別

| 檔 | 編碼重點 |
|----|----------|
| `npc/**/*.txt` | 中文對話 **Big5**；勿 UTF-8 整檔覆寫 |
| `iteminfo_sak.lub` 等 | Big5 文字 + EUC-KR resource；見 `client-encoding` rule／skill |

詳細編輯流程見 skill `npc-script-edit`。
