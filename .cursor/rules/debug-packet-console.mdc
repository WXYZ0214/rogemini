# 封包除錯：優先 map-server console

主人要求：**追查封包時優先看 map-server console／日誌**，不要先開 Frida／TCP 代理。

## 看哪裡

| 來源 | 路徑 |
|---|---|
| 控制台 | Pandas `map-server` 視窗（`console: on`） |
| 日誌檔 | `Pandas-1.2.4\log\map-msg_log.log`（`console_msg_log: 7`） |

篩選關鍵字：`[GUILD_LOGIN]`（公會登入／UI 時序）、`C->S 0x014f`（客戶端開公會窗請求）。

## 公會除錯標籤（`guild_login_trace` → `[Warning]`）

| 標籤 | 意義 |
|---|---|
| `member_joined:request_info` | 冷啟動，map 無公會快取 |
| `member_joined:connect_new_linked` | 重登，快取公會直接掛載 |
| `LoadEndAck:guild_ui` | LoadEndAck 後送公會 UI |
| `login_map_ready` | 已送 0x0b1b |
| `recv_info:login_finish` | char 回傳公會資料後補登入 |
| `guild_login_ui` | 補送 basicinfo／belonginfo 等 |
| `post_login:guild_ui` | 登入約 1.5s 後 timer 補送 |
| `GuildRequestInfo` + `C->S 0x014f` | **客戶端成功發開公會封包** |
| `GuildCheckMaster` | 客戶端 0x014d／0x0bb0 查公會長 |

**重登公會失敗**：通常沒有 `GuildRequestInfo`／`0x014f`，但有 `connect_new_linked` 與 S→C 補送。

## 何時才用外部工具

- console 已確認伺服器沒收到 C→S，需比對客戶端是否真的沒送
- 需看 S→C 封包順序／大小（例如簽到 UI 66KB 蓋包）
- 工具：`tools/map_packet_proxy.py`、`tools/exe_packet_monitor.py`（次選）

PowerShell 篩選日誌：

```powershell
Select-String -Path 'C:\Users\adi\Desktop\Pandas-1.2.4\log\map-msg_log.log' -Pattern 'GUILD_LOGIN|0x014f' | Select-Object -Last 40
```
