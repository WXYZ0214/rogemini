# 源代碼修改與部署規則

> ⚠ 本檔較舊；與 `AGENTS.md`、`.cursor/rules/*.mdc` 衝突時以後者為準（部署開服須主人明確下令、編譯一律 `.\安全編譯.ps1`）。
>
> ⛔ **`npc/**/*.txt` 是 Big5／CP950＋CRLF：禁止用任何 UTF-8 讀寫工具寫入**（檔案編輯工具、編輯器存檔／另存、Python 文字模式寫入、PowerShell `Set-Content`／`Out-File`）；只讀也別用編輯器分頁開。只能位元組方式改並先備份；改後跑 `python tools\check_npc_encoding.py <檔>` 必須嚴重 0。`攻城掠地.txt` 已被存壞 7 次。詳見 `AGENTS.md`、`.cursor/rules/encoding-and-file-ops.mdc`。

## 規則 1：所有修改必須在 Pandas-1.2.4 源代碼專案進行
- 源代碼專案路徑：`C:\Users\adi\Desktop\Pandas-1.2.4`
- 不得直接修改 `C:\Users\adi\Desktop\開服` 資料夾內的檔案
- 例外：部署後的設定調整（如 `grf-files.txt` 的 `data_dir` 路徑）可直接在開服資料夾修改，但必須同步回源代碼專案

## 規則 2：修改或編譯完成後必須部署到開服資料夾
- 開服資料夾路徑：`C:\Users\adi\Desktop\開服`
- 部署方式：執行 `C:\Users\adi\Desktop\Pandas-1.2.4\部署到開服資料夾.ps1`
- 部署內容：
  - 伺服器執行檔（login-server.exe, char-server.exe, map-server.exe, web-server.exe）
  - 工具執行檔（mapcache.exe, csv2yaml.exe, yaml2sql.exe, yamlupgrade.exe, map-server-generator.exe）
  - DLL 檔案（libmysql.dll, pcre8.dll, zlib.dll）
  - 啟動腳本（runserver.bat 等）
  - conf/ 設定目錄
  - db/ 資料庫目錄
  - npc/ 腳本目錄
  - sql-files/ SQL 目錄

## 規則 3：標準流程
1. 在 `Pandas-1.2.4` 修改源代碼
2. 編譯（Visual Studio 或 MSBuild）
3. 執行 `部署到開服資料夾.ps1` 部署
4. 在 `開服` 資料夾啟動伺服器（runserver.bat）
5. 更新 `record.md`（唯一變更紀錄；表格 `| 時間 | 動作 | 目標 | 說明 |`，最新一列放最上面）
