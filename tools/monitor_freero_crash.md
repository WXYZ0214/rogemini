# freero 閃退監控

在本機長駐偵測 `自由仙境\freero.exe` 啟動與結束；結束時自動蒐集 WER 事件、傾印與 `FreeRO_UI.log`，寫入可讀報告。

`Get-Process.Path` 在 nProtect 下常是空的，舊版會因此整隻漏抓。現在改用 `QueryFullProcessImageName`（`PROCESS_QUERY_LIMITED_INFORMATION`）對路徑，只追 `GameRoot\freero.exe`；另一個客戶端（例如 `RO樂園客戶端`）會記一筆 skip，不混進報告。事件摘要同時認繁中「例外狀況代碼／失敗的模組名稱／錯誤位移」。改完腳本要關掉舊監控視窗再雙擊 bat，才會吃到新邏輯。

## 檔案

| 檔案 | 說明 |
|------|------|
| `tools\monitor_freero_crash.ps1` | 主程式（UTF-8 BOM） |
| `tools\MonitorFreeroCrash.bat` | 一鍵啟動（ASCII） |
| `自由仙境\MonitorFreeroCrash.bat` | 同上，從客戶端目錄啟動 |
| `自由仙境\crash_reports\` | `monitor.log` 與每次 `YYYYMMDD_HHmmss\report.txt` |

## 啟動

1. 雙擊 `Pandas-1.2.4\tools\MonitorFreeroCrash.bat` 或 `自由仙境\MonitorFreeroCrash.bat`
2. 視窗標題：**FreeRO freero crash monitor**（請保持開啟，可最小化）
3. 再開 `freero.exe` 玩遊遊戲；閃退或關閉後約數秒會出現新報告目錄

### 參數（選用）

```text
powershell -File monitor_freero_crash.ps1 -GameRoot "C:\Users\adi\Desktop\自由仙境"
powershell -File monitor_freero_crash.ps1 -UseMiniDump    REM 將 HKCU LocalDumps DumpType 改為 1（mini）
powershell -File monitor_freero_crash.ps1 -NoHeartbeat    REM 關閉每 120 秒 alive 日誌
powershell -File monitor_freero_crash.ps1 -HeartbeatSec 300
```

## 停止

關閉監控 PowerShell 視窗即可。同一時間只允許一個實例（mutex `Global\FreeRO_FreeroCrashMonitor`）。

## 報告內容

每次 `freero` 結束會建立 `crash_reports\YYYYMMDD_HHmmss\`：

- `report.txt` — 繁中摘要（例外碼、模組、offset、DLL MD5、UI log 尾 80 行）
- `events.json` — 結構化中繼資料
- `win_events.json` — 近 2 分鐘含 freero 的 Application／System 事件（若有）
- `FreeRO_UI.log.tail.txt` — UI 日誌副本
- 新產生的 `*.dmp`（自 `%LOCALAPPDATA%\CrashDumps` 等複製，若有）

## LocalDumps 驗證

預期登錄路徑（使用者層，**非** `CurrentVersion\Wer`）：

```text
HKCU\Software\Microsoft\Windows\Windows Error Reporting\LocalDumps\freero.exe
  DumpFolder = %LOCALAPPDATA%\CrashDumps
  DumpType   = 2（完整）或 1（mini，加 -UseMiniDump）
  DumpCount  = 10
```

監控啟動時會記錄目前設定；若鍵不存在會自動建立 HKCU 預設值。

### 若仍無 .dmp

1. 監控加 **`-UseMiniDump`** 後重試（部分環境 mini 較易成功）
2. 以**系統管理員**建立 **HKLM** 同款 `LocalDumps\freero.exe`（路徑同上，改 HKLM）
3. **nProtect / GameGuard** 可能阻擋 WER 寫入傾印 — 仍可依 `report.txt` 內事件 1000／1001 的例外碼與模組判斷
4. 手動：`procdump -ma -e freero.exe` 或崩潰後對 `freero.exe` 用 WinDbg／事件檢視器匯出

## 建議測法

1. 先啟動監控，再開 freero
2. 測服登入 → 眼疾手快 → 可開 `@autofarm` 對照先前崩潰情境
3. 閃退後開最新 `crash_reports\...\report.txt`，對照 `Faulting module` 是 `freero.exe`、`ntdll.dll`、`FreeRO_UI.dll` 或 `npsc*.dll` 等