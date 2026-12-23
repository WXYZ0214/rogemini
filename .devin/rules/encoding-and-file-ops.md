---
trigger: always_on
description: 各類檔案的正確編碼（Big5 NPC、ASCII bat、BOM ps1、yml、lub）、存檔後驗證，以及 Windows 檔案操作常見坑
source: .cursor/rules/encoding-and-file-ops.mdc
---

# 檔案編碼與檔案操作

## 編碼對照（存錯就壞）

| 檔案 | 編碼 | 存錯的後果 |
|---|---|---|
| `npc/**/*.txt`（中文 NPC） | **Big5／CP950＋CRLF** | 中文變「�」、mes 亂碼 |
| `npc/scripts_custom.conf` | UTF-8＋CRLF | — |
| 所有 `.bat` | **純 ASCII、無 BOM、CRLF**（中文訊息改英文） | cmd 誤解析（「'E' 不是內部或外部命令」） |
| `.ps1`（含中文，如 `安全編譯.ps1`） | **UTF-8 with BOM** | PowerShell 5.1 當 Big5 讀 → 解析失敗（10-10 曾發生） |
| `db/**/*.yml` | UTF-8，**單一 BOM 或無 BOM** | 雙重 BOM → 整檔道具消失 |
| `iteminfo_sak.lub`／`titletable.lub`／`SkillTreeView.lub` 等 | CP950＋EUC-KR bytes，**PowerShell Latin1 1:1** | 蘋果圖、Resource File Loading fail |
| `DeleteList.txt` | UTF-8 無 BOM | — |
| `local_version.txt` | 純數字、無換行、無 BOM | 更新器判斷錯 |
| `.md`／`.mdc` | UTF-8 | — |

## Big5 NPC 檔：AI 編輯工具會存成 UTF-8

- **不要用一般文字編輯工具（StrReplace／Write 等以 UTF-8 讀寫的工具）直接改 Big5 檔**。`npc/custom/攻城掠地.txt` 測服已 **7 次**被存成 UTF-8（10-03 多次、10-07、10-08、10-10、10-12 23:59、10-15 23:39），每次都要從備份／正式服同版還原。
- **禁止清單**（任何 AI 都一樣）：`StrReplace`／`Write`、編輯器分頁開檔再存／另存、Python 文字模式 `open(...,'w')`／`write_text()`、PowerShell `Set-Content`／`Out-File`／`Get-Content` 後寫回。**只讀**也用 `Read`／`Grep` 或位元組讀，不要在編輯器分頁開著 npc txt。
- **「主人沒開也會壞」**：10-12 與 10-15 兩次都在 **Cursor 重啟（自動更新）後 10～13 秒、同一秒寫回約 10 個檔**（其他 md／yml／ps1 剛好是 UTF-8 所以沒事），查不到任何 AI 工具對該檔的寫入呼叫 → 是編輯器還原分頁／工作副本時以 UTF-8 存回；分頁可能是 AI 或之前操作開的。對策：`.vscode/settings.json` 已把 npc txt（`files.associations`→`objective-c`）固定 `cp950`、關自動存檔；分頁用完就關。
- **自動防護**：`.cursor/hooks.json`＋`.cursor/hooks/npc_encoding_guard.py`——AI 用編輯工具寫 `npc/**/*.txt` 直接拒絕；編輯工具／Shell 碰到 npc txt 後自動驗 FFFD／BOM／單獨 LF 增加，不合格把警告塞給 agent 並寫 `logs/npc_encoding_guard.log`。收到警告＝立刻從備份位元組還原。
- **部署前／懷疑壞掉時**：`python tools\check_npc_encoding.py`（唯讀掃 `npc\` 全部 .txt；回傳碼 1＝有 FFFD／BOM）。
- 安全做法：PowerShell `GetEncoding('ISO-8859-1')` 讀寫 bytes，中文用 `GetEncoding(950).GetBytes()` 轉後嵌回；或 Python `open(...,'rb')` 做 bytes 替換（中文用 `.encode('cp950')`），**不要整檔 decode 再 encode**。
- **存檔後必驗**（任一不符就還原備份）：

```powershell
$b=[IO.File]::ReadAllBytes($path); $s=[Text.Encoding]::GetEncoding('ISO-8859-1').GetString($b)
"FFFD=" + ([regex]::Matches($s,"\xEF\xBF\xBD").Count)   # 必須 0
"BOM=" + ($b[0] -eq 0xEF)                                  # 必須 False
"LFonly=" + ([regex]::Matches($s,"(?<!\r)\n").Count)       # 原本 CRLF 檔應為 0
```

  再用 `[Text.Encoding]::GetEncoding(950).GetString($b)` 抽看中文正常，並與備份比對只改到預期的行。
- PowerShell 5.1 沒有 `[Text.Encoding]::Latin1`，要用 `GetEncoding('ISO-8859-1')`。終端機顯示亂碼不代表檔案壞了，先設 `[Console]::OutputEncoding=[Text.Encoding]::UTF8` 或寫到檔案再看。

## Windows 檔案操作坑

- `robocopy` 回傳 **0～7 都算成功**（1＝有複製檔案），≥8 才是失敗。
- **執行中的 exe 不能覆蓋或刪除**（可以改名）：換 exe 前先確認進程已停。
- 大檔（zip、grf、exe）先寫 `<名>.new` → 驗證 MD5 → 再改名，避免別人讀到半個檔；舊檔改名保留，由主人決定刪除。
- yml／lub 複製用 `[IO.File]::ReadAllBytes`／`WriteAllBytes`（或 `[IO.File]::Copy`），不要用會轉碼的寫法；不要用 `Set-Content`／`Out-File` 寫這些檔。
- 臨時腳本放 `%TEMP%`，用完刪除。
