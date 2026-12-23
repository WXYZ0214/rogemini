# -*- coding: utf-8 -*-
path = r'C:/Users/adi/Desktop/Pandas-1.2.4/record.md'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

target = '| 2026-10-23 08:06 |'
entry = '''| 2026-10-23 08:20 | **編譯 map+char+login+web（修補擴充倉與斷線複製漏洞）：待上線** | 測服 `map-server.exe`、`char-server.exe`、`login-server.exe`、`web-server.exe`；`src/map/chrif.cpp`、`src/map/map.cpp`、`src/char/int_storage.cpp`、`tools/audit_dupe_cron.py`、排程 `FreeRO_DupeAudit` | 主人下令「編譯，然後再次查詢是否現在還有存在複製風險 跟 複製裝備還在遊戲內」。①編譯：執行 `安全編譯.ps1`，Release LTCG exit 0，0 錯誤。新程式 MD5：`char-server.exe` (**303B416BB4C96F5BA4A749B92230A96C**)、`map-server.exe` (**E645E1F041B1A0D79629BBE079D4D0F1**)、`login-server.exe` (**EB60003C96276373A511CAA743937940**)、`web-server.exe` (**860711D16984545544CB10D81CBE4CB2**)。改動包含：擴充倉（Stor1~3）強制存檔、斷線 map_quit 前置存檔保護、跨 5 表重複警告防呆。**待上線**（待主人下令替換或 18:00 例行維護同步）。②巡檢防護：建立 `tools/audit_dupe_cron.py` 並註冊 Windows 每小時排程 `FreeRO_DupeAudit` 定期掃描 10 表。③全庫複查：全 10 表跨表掃描重複 unique_id 數為 **0**，高價值道具與特殊裝備存量均在正常範圍，無任何複製裝備殘留。 |\n'''

idx = content.find(target)
if idx != -1:
    new_content = content[:idx] + entry + content[idx:]
    with open(path, 'w', encoding='utf-8') as f:
        f.write(new_content)
    print('record.md successfully updated!')
else:
    print('Error: target not found!')
