# Discord Bot 正式服守護（取代／並存 Watchdog）

## 做什麼

以 **`dc機器人`** 為主：

1. **定期自檢**（預設每 **5 分鐘**，`.env` 的 `HEALTH_INTERVAL_MIN`）→ **一般只偵測／log／可選告警，不 start／restart**
2. **例外：map 軟假死（soft_freeze）** → 定期自檢也會 **先 memory dump → 只重啟 map**（不動 login／char／web；不冷啟動）
3. 玩家打 **`/無法連線`** → 立即檢測；**有開但異常**才重啟；**四端都沒開 → 不啟動**
4. 範圍：開服四端 `login`／`char`／`map`／`web-server`（路徑 `C:\Users\adi\Desktop\開服`）
5. **不管 ROWEB**（`:3338`）；`web`＝rAthena `web-server.exe`（`:3000`）

腳本：`開服\tools\server_health.ps1`（鏡像：`Pandas-1.2.4\tools\server_health.ps1`）

## 對玩家主文案（三句）

| 情況 | 主文案 | 誰會動作 |
|---|---|---|
| 四端正常 | **目前伺服器無異常** | 不動作 |
| 有開但異常（埠掛／軟假死／部分掛掉） | **伺服器重新啟動中** | `/無法連線` 的 recover；**軟假死另可由定期自檢自動 dump＋只重啟 map** |
| 四端都沒開 | **目前伺服器正在維護中** | **不冷啟動**（維護可能故意關） |

> 已廢止「正在啟動伺服器」作為冷開服文案：全沒開時 bot **不會**自動開服。

## 判定規則（避免玩家網路誤重啟）

| 狀態 | 條件 | 定期自檢 | `/無法連線` |
|---|---|---|---|
| 正常 | 四端進程路徑＝開服 **且** 埠 6900／6121／5121／3000 在聽 | 只記 log | 回「目前伺服器無異常」 |
| 四端都沒開 | 開服路徑下四個 exe 皆無 | 告警（可選 DC），**不啟動** | 回「目前伺服器正在維護中」，**不啟動** |
| 埠異常 | 進程在但埠沒聽 | 告警，**不重啟** | 殺該 exe → 再啟動；「伺服器重新啟動中」 |
| map 軟假死 | 進程＋埠在，但 CPU≈凍 **且**（CLOSE_WAIT≥3 **或** `map-msg_log` 停更≥10 分） | **先 memory dump → 只殺／重啟 map**；閒聊＋管理頻道公告 | **先 memory dump** → 殺 map → 重啟；「伺服器重新啟動中」 |
| 部分沒開（非全沒） | 至少一端仍在跑、其餘 down | 告警，**不補開** | 補起缺的端＋必要時重啟異常端 |
| 複檢不符 | 第一次異常、等約 8 秒再查已正常 | — | **不動作** |

另有：

- 維護窗 **17:55–18:30**：定期軟假死與 `/無法連線` 都只報不重啟
- `開服\watchdog_pause.flag` 存在：跳過 recover／軟假死自動重啟
- **30 分鐘內最多 3 次**自動恢復，超過則暫停並 DC 公告（狀態：`開服\log\bot_health_state.json`）
- `/無法連線` 同一人冷卻預設 **120 秒**
- 定期告警開關：`.env` 的 `HEALTH_NOTIFY_DETECT`（預設開；`0`＝一般異常只寫 log 不貼頻道；**軟假死自動恢復仍會公告**）

## 軟假死記憶體傾印（2026-11-14）

判定 **map soft_freeze**、**即將 Kill 前**，會先嘗試寫 dump（定期自檢與 `/無法連線` 皆同）：

- 目錄：`開服\log\dumps\`
- 檔名：`map-server_softfreeze_<yyyyMMdd_HHmmss>_PID<pid>.dmp`
- 旁註：同名 `.txt`（成功／失敗摘要）；詳細亦寫 `開服\log\bot_health.log`
- 順序：`procdump`（PATH 或 `開服\tools\procdump*.exe`；若無則嘗試下載 Sysinternals zip 到 tools）→ `MiniDumpWriteDump`（dbghelp）→ `comsvcs.dll MiniDump`
- **dump 失敗不阻擋重啟**
- JSON 結果含 `dump_ok`／`dump_path`／`dump_method`／`dump_note`（bot 公告用）

**禁止**對健康中的正式 map 做完整 dump 測試（會卡顿）。路徑／DryRun 驗證即可。

## 舊 Watchdog 排程（已停用）

排程 **`FreeRO_WatchdogMap`**（`開服\watchdog_map.ps1`）已於 **2026-11-14** 由主人下令 **Stop＋Disable**。  
正式服守護改由 Discord bot（定期自檢＋軟假死例外自動 dump／只重啟 map；其他異常靠 `/無法連線` recover）。

若需再啟用舊 Watchdog（不建議與 bot recover 並存）：

```powershell
Enable-ScheduledTask -TaskName 'FreeRO_WatchdogMap'
Start-ScheduledTask -TaskName 'FreeRO_WatchdogMap'
```

暫停 bot recover／軟假死自動重啟：放置 `開服\watchdog_pause.flag`（空檔即可）。

## 主人要重開什麼

改完 `dc機器人\bot.js`／`.env` 後，執行：

`C:\Users\adi\Desktop\dc機器人\重開機器人.bat`

（會註冊新的 slash `/無法連線`；Discord 可能要等數秒～1 分鐘才出現。）

## 手動 CLI（除錯）

```powershell
# 只檢查（若偵測 soft_freeze 會自動 dump＋只重啟 map；其他異常仍只告警）
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\adi\Desktop\開服\tools\server_health.ps1 -Mode check -Json

# DryRun：不殺進程；軟假死路徑只記「would dump／would kill」
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\adi\Desktop\開服\tools\server_health.ps1 -Mode check -Json -DryRun

# 檢查＋必要時恢復（正式環境才用；四端全沒開時仍拒絕冷啟動）
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\adi\Desktop\開服\tools\server_health.ps1 -Mode recover -Json -DryRun
```

解除「短時間多次重啟已暫停」：刪除或編輯 `開服\log\bot_health_state.json`（把 `halted` 改 `false`），或放置再移除 `watchdog_pause.flag` 後依情況處理。
