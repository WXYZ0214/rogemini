---
name: client-encoding
description: >-
  安全編輯自由仙境 Big5+EUC-KR／CP950 客戶端檔（iteminfo_sak.lub、titletable.lub、
  SkillTreeView.lub／skilltreeview.lua）。
  Use when editing iteminfo, titletable, SkillTreeView, skilltreeview, PrivateAirplane lub,
  client Big5, CP950, resource name, skill tab mojibake, or fixing apple icon /
  Resource File Loading fail.
---

# 客戶端編碼安全編輯

適用（中文顯示文字皆 **CP950／Big5**；resource 路徑常混 **EUC-KR**）：

| 檔案 | 路徑（本機 `自由仙境`） |
|------|-------------------------|
| `iteminfo_sak.lub` | `System\iteminfo_sak.lub` |
| `titletable.lub` | `data\luafiles514\lua files\datainfo\titletable.lub` |
| **`SkillTreeView.lub`**／**`skilltreeview.lua`** | `data\luafiles514\lua files\skillinfoz\` |
| 其他含中文的 `.lub`／`.lua` | 同思路；勿當 UTF-8 存 |

## 絕對禁止

- Python `decode('big5')` / `encode('big5')` 整檔改寫
- 一般 UTF-8 編輯器直接存檔覆蓋上述檔
- `Set-Content -Encoding utf8`／IDE「另存 UTF-8」寫入含中文的 SkillTreeView／iteminfo／titletable

## 正確方式（Latin1 1:1）

```powershell
$path = "C:\Users\adi\Desktop\自由仙境\System\iteminfo_sak.lub"
# SkillTreeView 例：
# $path = "C:\Users\adi\Desktop\自由仙境\data\luafiles514\lua files\skillinfoz\SkillTreeView.lub"
Copy-Item $path "$path.backup_$(Get-Date -Format 'yyyyMMdd')"
$bytes = [System.IO.File]::ReadAllBytes($path)
$latin1 = [System.Text.Encoding]::GetEncoding("ISO-8859-1")
$big5 = [System.Text.Encoding]::GetEncoding(950)
$text = $latin1.GetString($bytes)
function T($s) { $latin1.GetString($big5.GetBytes($s)) }

# 搜尋/替換中文時用 T("...")
# 寫回：
$newBytes = $latin1.GetBytes($text)
[System.IO.File]::WriteAllBytes($path, $newBytes)
```

## 搜尋陷阱

```powershell
# 正確
$block.IndexOf(", identifiedDescriptionName = {")
# 錯誤（會命中 unidentified...）
$block.IndexOf("identifiedDescriptionName = {")
```

## 稱號 titletable.lub

- 路徑：`自由仙境\data\luafiles514\lua files\datainfo\titletable.lub`
- Big5 寫入；改完**重啟客戶端**（不是只重啟伺服器）
- 詳見 `AGENTS.md` 稱號章節

## SkillTreeView（技能欄分頁・血淚）

- 分頁標籤（「初學者」「1轉職業」等）必須維持 **CP950** bytes
- UTF-8 誤存 → 左側分頁變「穠機職？」類 **mojibake**（高位元組被拆成 C2/C3…）
- 掛自創技：優先只改 `FR_*` 常數／格位數字；中文標籤能不動就不動
- 壞了可對照好檔：`D:\rogrf\data\luafiles514\lua files\skillinfoz\SkillTreeView.lub`（已發布且 MD5 可信時）
- 改完**重開 freero**，確認分頁中文正常（見 `custom-skill` skill）

## 驗證

用 Latin1 讀回後，以 Big5 解碼顯示區塊；比對 `identifiedResourceName`／分頁中文字串 bytes 與備份（或 `D:\rogrf`）一致。

## 自創圖資料夾名（桌面 vs 網頁）

自造 ASCII resource name 時，同一組 CP949 bytes 在磁碟上是三個不同資料夾。只建韓文 `아이템`／`유저인터페이스`，繁中 Windows 的 `freero.exe` 會彈 `Resource File Loading fail`。完整表、Python 算法、檢查清單見 `新增道具.md`「自創圖示三套資料夾名」。

| 用途 | 韓文 Unicode | 桌面 Windows CP950（freero `CreateFileA`） | 網頁 Latin-1 |
|------|--------------|---------------------------------------------|--------------|
| 掉落 spr/act | `아이템` | `嬴檜蠱` | `¾ÆÀÌÅÛ` |
| 背包／說明 bmp | `유저인터페이스` | `嶸盪檣攪`＋`U+F6F4`＋`檜蝶`（勿用 Python `む`） | `À¯ÀúÀÎÅÍÆäÀÌ½º` |

桌面名必須用 `MultiByteToWideChar(950)` 計算，見 `新增道具.md`「自創圖示三套資料夾名」。
