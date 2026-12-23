# GM 指令完整清單

> **來源**：`src/map/atcommand.cpp` 中的 `atcommand_base[]` 陣列
> **更新日期**：2026-10-10
> **指令前綴**：遊戲內使用 `@` 前綴，控制台無前綴

---

## Pandas 自訂指令

| 指令 | 功能 | 備註 |
|------|------|------|
| `@recallmap` | 召喚當前（或指定）地圖的玩家到身邊 | Sola丶小克 |
| `@crashtest` | 執行崩潰測試，故意觸發地圖伺服器崩潰 | Sola丶小克 |
| `@title` | 給角色設定一個指定的稱號 ID | Sola丶小克 |
| `@riftch1`～`@riftch25` | 《裂界紀元》各章進度／入侵狀態 | GM 60；腳本 `bindatcmd` |
| `@riftstory` | 一次列出 Ch1～Ch25 進度 | GM 60 |
| `@opoint`／`@onlinepoint` | 查詢／扣除線上積分 `#ONLINE_POINT`（2026-10-10 起 `add` 停用、`set` 只能調低：積分可換含 P點的轉蛋 39116） | GM 60；`線上積分.txt` |
| `@dpoint`／`@dungeonpoint` | 查詢／加減副本積分 `#DUNGEON_POINT` | GM 60；`積分專員.txt` |
| `@gpoint`／`@gamepoint` | 查詢／加減遊戲積分 `#GAME_POINT` | GM 60；`積分專員.txt` |
| `@coll` | 典藏系統（測服 2026-10-11）：無參數＝聊天欄列出自己帳號典藏與加成／`reload` 從 DB 重讀快取／`reset` 清空**自己帳號**典藏（GM 99；測試用）；無「直接加收藏」指令 | GM 60；`典藏系統.txt` |
| `@star`／`@starchart`／`@star2`～`@star7` | 星芒盤一～七：查詢／`frag`／`reset`（清七盤）／`unlock`／`apply`；四＝負重移速、五＝爆傷魔攻、六＝暴擊物攻、七＝生存 | GM 60；`星盤系統.txt`；成功率≤50% |
| `@midautumn` | 中秋活動：`status`／`on`／`off`／`spawn`／`clear` | GM 60；`活動_月圓中秋.txt` |
| `@siege` | 攻城掠地（伊斯魯德護村）：`start` 開場／`stop` 中止（不判勝負）／`status` 查進度／`win`／`lose` 強制結束並套全服效果 | GM 99；`攻城掠地.txt`；另每天 21:30 自動開場（21:25 預告） |
| `@talentgm` | 天賦點數：`point <n>` 給自己加點（負數＝扣點，寫回 SQL 並即時同步）／`clear` 清空此角色全部天賦（點數、已學節點、技能格歸 0）。給別人用 `#talentgm 角色名 point <n>` | GM 60（`#` 對他人需 GM 99）；`天賦系統.txt` |
| `@dclink` | 玩家用：`@dclink <6 碼>` 綁定 Discord 帳號（碼由 Discord Bot `/link` 取得，寫入 `discord_link`） | 所有玩家；`dclink.txt`（2026-10-13 測服＋正式） |
| `@talent` | 玩家用：`web` 開天賦網頁／`info`／`sync`／`skill` 技能格／`learn <id>`／`reset` 洗點 | 所有玩家；`天賦系統.txt` |
| `@gmforge` | 叫出隱藏 NPC「GM裝備工坊」，製作武器／防具並指定最多 5 條付魔（同一附魔可重複選；測服 2026-10-22）。`@gmforge hide` 收起 | 僅群組 99（GM 等級 99）；`npc/custom/GM裝備工坊.txt`；測服＋開服（開服腳本仍擋重複，須另下同步） |
| `@suspend`／`@離線` | 使角色進入離線掛機模式（一般玩家可用） | Sola丶小克 |
| `@afk` | 使角色進入離開模式（一般玩家可用） | Sola丶小克 |
| `@aura` | 啟用指定的光環組合 | Sola丶小克 |
| `@reloadlaphinedb` | 重新載入 Laphine 資料庫 | Sola丶小克 |

---

## 傳送與定位

| 指令 | 功能 |
|------|------|
| `@warp` / `@mapmove` | 傳送到指定地圖座標 |
| `@where` | 顯示目前所在位置 |
| `@jumpto` | 跳到指定玩家身邊 |
| `@jump` | 跳到指定座標 |
| `@go` | 傳送到主要城鎮（編號或名稱） |
| `@save` | 儲存重生點 |
| `@load` | 回到儲存點 |
| `@memo` | 記憶傳送點 |
| `@addwarp` | 新增傳送點 |

---

## 玩家資訊查詢

| 指令 | 功能 |
|------|------|
| `@who` | 顯示線上玩家清單 |
| `@who2` | 顯示線上玩家（含職業/等級） |
| `@who3` | 顯示線上玩家（含位置） |
| `@whomap` | 顯示當前地圖玩家 |
| `@whomap2` | 顯示當前地圖玩家（含職業/等級） |
| `@whomap3` | 顯示當前地圖玩家（含位置） |
| `@whogm` | 顯示線上 GM |
| `@users` | 顯示各地圖玩家數量統計 |

---

## 角色管理

| 指令 | 功能 |
|------|------|
| `@blvl` | 提升基礎等級 |
| `@jlvl` | 提升職業等級 |
| `@glvl` | 提升公會等級 |
| `@jobchange` | 變更職業 |
| `@allskill` | 學習所有技能 |
| `@questskill` | 學習任務技能 |
| `@lostskill` | 遺忘任務技能 |
| `@str` / `@agi` / `@vit` / `@int` / `@dex` / `@luk` | 設定六屬性數值 |
| `@pow` / `@sta` / `@wis` / `@spl` / `@con` / `@crt` | 設定六特質數值 |
| `@stpoint` | 給予狀態點數 |
| `@trpoint` | 給予特質點數 |
| `@skpoint` | 給予技能點數 |
| `@allstats` | 全屬性最大化 |
| `@alltraits` | 全特質最大化 |
| `@zeny` | 設定 Zeny 金額 |
| `@speed` | 設定移動速度 |
| `@model` | 變更外觀（髮型/髮色/服裝色） |
| `@dye` | 變更服裝顏色 |
| `@hairstyle` | 變更髮型 |
| `@haircolor` | 變更髮色 |
| `@changesex` | 變更性別 |
| `@changecharsex` | 變更角色性別 |
| `@mount` | 騎乘/解除騎乘寵物 |
| `@fakename` | 設定假名 |
| `@size` | 變更角色大小 |
| `@spiritball` | 設定氣球數量 |
| `@soulball` | 設定靈球數量 |
| `@set` | 設定變數（2026-10-10 起禁止寫入 `#CASHPOINTS`／`#KAFRAPOINTS`／`#NEWBIE_BOX_GOT`／`#ONLINE_POINT`／`ONLINE_POINT`，可查詢） |
| `@font` | 設定字體 |
| `@fontcolor` | 設定字體顏色 |
| `@bodystyle` | 變更身體樣式 |
| `@adopt` | 收養子女 |

---

## HP / SP / 狀態

| 指令 | 功能 |
|------|------|
| `@heal` | 治療 HP/SP |
| `@healap` | 治療 AP |
| `@alive` | 復活自己 |
| `@option` | 設定狀態選項（隱身/鋼鐵等） |
| `@hide` | 隱身 |
| `@kill` | 殺死指定玩家 |
| `@killer` | 開啟/關閉殺人模式 |
| `@killable` | 開啟/關閉可被攻擊 |
| `@displaystatus` | 顯示指定狀態效果 |
| `@displayskill` | 顯示技能資訊 |
| `@displayskillcast` | 顯示技能詠唱資訊 |
| `@displayskillunit` | 顯示技能單元資訊 |
| `@skillid` | 依 ID 使用技能 |
| `@useskill` | 使用指定技能 |
| `@skillon` | 開啟地圖技能 |
| `@skilloff` | 關閉地圖技能 |
| `@skilltree` | 顯示技能樹 |
| `@reset` | 重置技能/屬性 |
| `@resetskill` | 重置技能 |
| `@resetstat` | 重置屬性 |
| `@repairall` | 修理所有裝備 |
| `@identify` | 鑑定單一物品 |
| `@identifyall` | 鑑定所有物品 |

---

## 物品管理

| 指令 | 功能 |
|------|------|
| `@item` | 給予物品（2026-10-10 起 P點道具一律擋，見文末「GM 禁止產生 P點」） |
| `@itemall` | 發送物品給所有線上玩家（含自己；用法：`@itemall <物品名稱/ID> {<數量>}`，數量預設 1） |
| `@itemmap` | 發送物品給當前地圖線上玩家（含自己；用法：`@itemmap <物品名稱/ID> {<數量>}`，數量預設 1） |
| `@item2` | 給予物品（含屬性/卡片/精鍊） |
| `@rentitem` | 租借物品 |
| `@itembound` | 給予綁定物品 |
| `@itembound2` | 給予綁定物品（含屬性） |
| `@itemreset` | 清除身上所有物品 |
| `@iteminfo` | 顯示物品資訊 |
| `@whodrops` | 查詢誰掉落指定物品 |
| `@clearstorage` | 清空倉庫 |
| `@cleargstorage` | 清空公會倉庫 |
| `@clearcart` | 清空手推車 |
| `@dropall` | 丟棄身上所有物品 |
| `@stockall` | 將身上所有物品存入倉庫 |
| `@storeall` | 將身上所有物品存入倉庫 |
| `@delitem` | 刪除指定物品 |
| `@produce` | 製作裝備（含屬性/卡片） |
| `@refine` | 精鍊裝備 |
| `@grade` | 裝備評級 |
| `@setcard` | 設定卡片 |

---

## 怪物管理

| 指令 | 功能 |
|------|------|
| `@monster` | 召喚怪物 |
| `@monstersmall` | 召喚小體型怪物 |
| `@monsterbig` | 召喚大體型怪物 |
| `@killmonster` | 殺死當前地圖怪物 |
| `@killmonster2` | 殺死當前地圖怪物（不含玩家召喚） |
| `@summon` | 召喚怪物作為同伴 |
| `@mobsearch` | 搜尋怪物資訊 |
| `@mobinfo` | 顯示怪物資訊 |
| `@monsterignore` | 開啟/關閉怪物無視模式 |
| `@showmobs` | 顯示地圖上怪物位置 |

---

## 倉庫與交易

| 指令 | 功能 |
|------|------|
| `@storage` | 開啟個人倉庫 |
| `@guildstorage` | 開啟公會倉庫 |
| `@cart` | 開啟手推車 |
| `@trade` | 與指定玩家交易 |
| `@send` | 發送物品給指定玩家 |
| `@autotrade`／`@at`／`@離線商店` | 開啟離線掛店（需先擺攤／收購；一般玩家可用） |
| `@changegm` | 變更公會會長 |
| `@changeleader` | 變更隊伍隊長 |

---

## 隊伍與公會

| 指令 | 功能 |
|------|------|
| `@party` | 建立隊伍 |
| `@guild` | 建立公會 |
| `@breakguild` | 解散公會 |
| `@partysharelvl` | 設定隊伍共享等級差 |
| `@partyoption` | 設定隊伍選項 |
| `@invite` | 邀請加入隊伍/決鬥 |
| `@join` | 加入頻道 |
| `@leave` | 離開隊伍/決鬥 |
| `@guildspy` | 監聽公會頻道 |
| `@partyspy` | 監聽隊伍頻道 |
| `@clanspy` | 監聽氏族頻道 |
| `@guildrecall` | 召喚公會全體成員 |
| `@partyrecall` | 召喚隊伍全體成員 |
| `@recall` | 召喚指定玩家 |
| `@recallall` | 召喚全伺服器玩家 |
| `@channel` | 頻道管理 |

---

## PVP / GVG / 戰場

| 指令 | 功能 |
|------|------|
| `@pvpoff` | 關閉 PVP |
| `@pvpon` | 開啟 PVP |
| `@gvgoff` | 關閉 GVG |
| `@gvgon` | 開啟 GVG |
| `@agitstart` | 開始攻城戰（FE） |
| `@agitend` | 結束攻城戰（FE） |
| `@agitstart2` | 開始攻城戰（SE）（目前停用） |
| `@agitend2` | 結束攻城戰（SE）（目前停用） |
| `@agitstart3` | 開始攻城戰（TE） |
| `@agitend3` | 結束攻城戰（TE） |
| `@duel` | 發起決鬥 |
| `@accept` | 接受決鬥 |
| `@reject` | 拒絕決鬥 |

---

## 寵物與人工生命體

| 指令 | 功能 |
|------|------|
| `@makeegg` | 製作寵物蛋 |
| `@hatch` | 孵化寵物蛋 |
| `@petfriendly` | 設定寵物親密度 |
| `@pethungry` | 設定寵物飢餓度 |
| `@petrename` | 寵物改名 |
| `@pettalk` | 寵物說話 |
| `@homlevel` | 提升人工生命體等級 |
| `@homevolution` | 人工生命體進化 |
| `@hommutate` | 人工生命體突變 |
| `@makehomun` | 製作人工生命體 |
| `@homfriendly` | 設定人工生命體親密度 |
| `@homhungry` | 設定人工生命體飢餓度 |
| `@homtalk` | 人工生命體說話 |
| `@hominfo` | 顯示人工生命體資訊 |
| `@homstats` | 顯示人工生命體數值 |
| `@homshuffle` | 隨機重置人工生命體數值 |
| `@feelreset` | 重置星/月/太陽的感覺 |
| `@hatereset` | 重置星/月/太陽的憎恨 |

---

## 廣播與聊天

| 指令 | 功能 |
|------|------|
| `@kami`／`@黃字`／`@系統廣播` | 全伺服器黃字廣播 |
| `@kamib`／`@藍字` | 全伺服器藍字廣播 |
| `@kamic` | 全伺服器自訂顏色廣播 |
| `@lkami` | 全伺服器左側廣播 |
| `@broadcast`／`@廣播`／`@公告` | 廣播（同 /b） |
| `@localbroadcast`／`@地圖廣播` | 當地圖廣播（同 /lb） |
| `@me` | 顯示動作訊息 |
| `@npctalk` | NPC 說話 |
| `@sound` | 播放音效 |
| `@noask` | 自動拒絕所有邀請 |

> 中文別名定義於 `conf/import/atcommands.yml`（權限同英文主指令）。修改後需含別名 Big5 轉碼的 map 重載／重啟。

---

## 地圖與環境

| 指令 | 功能 |
|------|------|
| `@gat` | 顯示地圖格子資訊 |
| `@mapinfo` | 顯示地圖資訊 |
| `@mapflag` | 顯示/設定地圖旗標 |
| `@mapexit` | 關閉地圖伺服器 |
| `@cleanmap` | 清除當前地圖地面物品 |
| `@cleanarea` | 清除指定區域地面物品 |
| `@npcmove` | 移動 NPC |
| `@shownpc` | 顯示隱藏的 NPC |
| `@hidenpc` | 隱藏 NPC |
| `@loadnpc` | 載入 NPC 腳本 |
| `@unloadnpc` | 卸載 NPC |
| `@unloadnpcfile` | 卸載 NPC 檔案 |
| `@reloadnpcfile` | 重新載入 NPC 檔案 |
| `@whereis` | 查詢 NPC/怪物位置 |
| `@idsearch` | 搜尋物品/怪物 ID |

---

## 天氣與視覺效果

| 指令 | 功能 |
|------|------|
| `@day` | 切換為白天 |
| `@night` | 切換為夜晚 |
| `@snow` | 下雪天氣 |
| `@sakura` | 櫻花天氣 |
| `@clouds` | 雲朵天氣 |
| `@clouds2` | 雲朵天氣 2 |
| `@fog` | 霧天天氣 |
| `@fireworks` | 煙火天氣 |
| `@leaves` | 落葉天氣 |
| `@clearweather` | 清除天氣效果 |
| `@effect` | 顯示指定特效 |
| `@misceffect` | 顯示雜項特效 |
| `@changelook` | 變更外觀類型 |

---

## 伺服器管理

| 指令 | 功能 |
|------|------|
| `@reload` | 重新載入所有設定 |
| `@reloaditemdb` | 重新載入物品資料庫 |
| `@reloadmobdb` | 重新載入怪物資料庫 |
| `@reloadskilldb` | 重新載入技能資料庫 |
| `@reloadscript` | 重新載入 NPC 腳本 |
| `@reloadatcommand` | 重新載入 GM 指令設定 |
| `@reloadbattleconf` | 重新載入戰鬥設定 |
| `@reloadstatusdb` | 重新載入狀態資料庫 |
| `@reloadpcdb` | 重新載入玩家資料庫 |
| `@reloadmotd` | 重新載入每日訊息 |
| `@reloadquestdb` | 重新載入任務資料庫 |
| `@reloadmsgconf` | 重新載入訊息設定 |
| `@reloadinstancedb` | 重新載入副本資料庫 |
| `@reloadachievementdb` | 重新載入成就資料庫 |
| `@reloadattendancedb` | 重新載入簽到資料庫 |
| `@reloadbarterdb` | 重新載入以物易物資料庫 |
| `@reloadauradb` | 重新載入光環資料庫 |
| `@setbattleflag` | 設定戰鬥參數 |
| `@uptime` | 顯示伺服器運行時間 |
| `@version` | 顯示伺服器版本 |
| `@rates` | 顯示伺服器倍率 |
| `@exp` | 顯示經驗值資訊 |
| `@time` | 顯示伺服器時間 |
| `@motd` | 顯示每日訊息 |
| `@refresh` | 刷新自己畫面 |
| `@refreshall` | 刷新全地圖玩家畫面 |
| `@adjgroup` | 調整玩家 GM 群組 |

---

## 封鎖與懲罰

| 指令 | 功能 |
|------|------|
| `@block` | 封鎖角色 |
| `@unblock` | 解除封鎖 |
| `@ban` | 封禁角色 |
| `@unban` | 解除封禁 |
| `@charban` | 角色封禁 |
| `@charunban` | 角色解除封禁 |
| `@kick` | 踢出指定玩家 |
| `@kickall` | 踢出所有玩家 |
| `@jail` | 關入監獄 |
| `@unjail` | 釋放離開監獄 |
| `@jailfor` | 關入監獄（指定時間） |
| `@jailtime` | 查詢剩餘監禁時間 |
| `@mute` | 禁言玩家 |
| `@unmute` | 解除禁言 |
| `@mutearea` | 區域禁言 |
| `@nuke` | 殺死指定玩家並掉裝 |

---

## 大範圍操作

| 指令 | 功能 |
|------|------|
| `@doom` | 殺死所有線上玩家 |
| `@doommap` | 殺死當前地圖所有玩家 |
| `@raise` | 復活所有線上玩家 |
| `@raisemap` | 復活當前地圖所有玩家 |
| `@disguise` | 變身為指定怪物/NPC |
| `@undisguise` | 取消變身 |
| `@disguiseall` | 全伺服器變身 |
| `@undisguiseall` | 全伺服器取消變身 |
| `@disguiseguild` | 公會變身 |
| `@undisguiseguild` | 公會取消變身 |
| `@sizeall` | 全伺服器變更大小 |
| `@sizeguild` | 公會變更大小 |
| `@follow` | 跟隨指定玩家 |
| `@dropall` | 丟棄所有物品 |

---

## 社交與生活

| 指令 | 功能 |
|------|------|
| `@marry` | 與指定玩家結婚 |
| `@divorce` | 離婚 |
| `@email` | 設定 Email |
| `@autoloot` | 自動撿取指定物品 |
| `@alootid` | 自動撿取指定 ID 物品 |
| `@autoloottype` | 自動撿取指定類型物品 |
| `@request` | 發送請求給 GM |
| `@commands` | 顯示可用指令清單 |
| `@charcommands` | 顯示角色可用指令 |
| `@noask` | 自動拒絕邀請 |
| `@allowks` | 允許搶怪 |

---

## 任務系統

| 指令 | 功能 |
|------|------|
| `@setquest` | 設定任務狀態 |
| `@erasequest` | 刪除任務記錄 |
| `@completequest` | 完成任務 |
| `@checkquest` | 查詢任務狀態 |

---

## 帳號與權限

| 指令 | 功能 |
|------|------|
| `@accinfo` | 查詢帳號資訊 |
| `@addperm` | 新增權限 |
| `@rmvperm` | 移除權限 |
| `@stats` | 顯示角色統計資料 |
| `@storagelist` | 顯示倉庫物品清單 |
| `@cartlist` | 顯示手推車物品清單 |
| `@itemlist` | 顯示身上物品清單 |

---

## 商店與 UI

| 指令 | 功能 |
|------|------|
| `@auction` | 開啟拍賣 UI |
| `@mail` | 開啟郵件 UI |
| `@cash` | ~~顯示/設定 Cash 點數~~ **2026-10-10 全面停用**（src 硬擋，`all_commands`／`#cash`／主控台皆無效） |
| `@points` | ~~設定 Kafra 點數~~ **2026-10-10 全面停用**（同 `@cash`） |
| `@refineui` | 開啟精鍊 UI |
| `@costume` | 變更服裝 |
| `@limitedsale` | 限時商店 |
| `@changedress` | 變更服裝樣式 |
| `@camerainfo` | 攝影機資訊 |
| `@resurrect` | 復活 |
| `@stylist` | 造型師 UI |
| `@enchantgradeui` | 附魔評級 UI |
| `@roulette` | 輪盤 UI（GM；一般玩家可用聊天 `/roulette` 或普隆德拉 **轉盤接待員** NPC 的 `open_roulette`） |
| `@addfame` | 增加名聲 |
| `@clone` | 複製角色為怪物 |
| `@slaveclone` | 複製為僕從怪物 |
| `@evilclone` | 複製為敵對怪物 |
| `@cloneequip` | 複製裝備 |
| `@clonestat` | 複製數值 |
| `@tonpc` | 傳送到指定 NPC |

---

## 顯示設定

| 指令 | 功能 |
|------|------|
| `@showexp` | 顯示/隱藏經驗值提示 |
| `@showzeny` | 顯示/隱藏 Zeny 提示 |
| `@showdelay` | 顯示/隱藏技能延遲提示 |
| `@ksprotection` | 搶怪保護設定 |

---

## VIP 系統（需啟用 VIP_ENABLE）

| 指令 | 功能 |
|------|------|
| `@vip` | VIP 管理 |
| `@showrate` | 顯示 VIP 倍率 |

---

## 其他

| 指令 | 功能 |
|------|------|
| `@help` | 顯示指令說明 |
| `@langtype` | 顯示語言類型（未啟用訊息重組時） |
| `@fullstrip` | 脫除所有裝備 |
| `@gmotd` | 顯示 GM 每日訊息 |
| `@mount2` | 騎乘/解除騎乘（新系統） |
| `@ksprotection` | 搶怪保護 |

---

---

## 相關 GM NPC（非 @ 指令）

| 位置 | 名稱 | 說明 |
|------|------|------|
| `prt_in` 38,104 | 自動公告機 | 僅 `getgmlevel() >= 1`；設定間隔／新增／刪除公告；輪播 `announce`；SQL：`auto_announce`；間隔：`$auto_ann_interval` |
| `prontera` 161,180 | 推文管理人 | `getgroupid()==80`（高級GM）或 `99`（Admin）出現「審核推廣」：待審清單／取消資格／一鍵通過（推廣寶石×1 郵件）；一般玩家僅回報／兌換 |
| `prontera` 149,193 | 贊助專員 | 僅 AID **2000000**（`<REDACTED_ACCOUNT>`）出現「審核申請」；通過才入帳 `#CASHPOINTS`（見 `贊助專員.md`） |
| `prontera` 148,169 | 新人獎勵專員 | `getgmlevel() > 98` 出現「審核新人獎勵申請」：看待審清單（標 `[DC重複]`／`[同IP]`）→ 單筆詳情 → 通過發 150 P點＋（新制）300 萬 Zeny／駁回填原因；表 `newbie_cash_claim`（見 `贊助專員.md`「新人獎勵審核」） |

---

> **備註**：
> - 部分指令有使用限制（`ATCMD_NOCONSOLE` = 控制台不可用、`ATCMD_NOSCRIPT` = 腳本不可用、`ATCMD_NOAUTOTRADE` = 離線掛店不可用）
> - 指令可用性取決於玩家 GM 群組（`group_id`）的權限設定
> - 詳細權限設定請參考 `conf/groups.conf`

---

## GM 禁止產生 P點（2026-10-10；測服＋正式 map-server 已生效）

所有 GM 群組（含 99 管理員 `all_commands`）都不能憑空產生商城點數／Kafra 點數或 P點道具；擋在 `src/map/atcommand.cpp`（2026-10-10 08:40 已編譯並換上正式 `map-server.exe`），玩家正常儲值／活動／腳本發點不受影響。**玩家儲值只走贊助專員 NPC**；GM 不得用任何指令替玩家加點。AI 規則：`.cursor/rules/gm-no-cash.mdc`。

| 途徑 | 封鎖方式 |
|---|---|
| `@cash`／`@points`／`@現金點數`／`@免費點數`、`#cash`／`#points`、主控台 `admin:@cash` | 指令整個停用（加減都不行） |
| `@set` 寫入 P點相關變數 | 擋 `#CASHPOINTS`、`#KAFRAPOINTS`、`#NEWBIE_BOX_GOT`、`#ONLINE_POINT`、`ONLINE_POINT`（查詢可） |
| `@item`／`@itembound`／`@item2`／`@itembound2`（含卡槽）／`@itemall`／`@itemmap`／`@rentitem`／`@produce`／`@setcard`、`#item` 等 | P點道具清單＋自動偵測（道具腳本含 `cashpoints`／`kafrapoints`／`F_NewbieBox`）→ 拒絕 |
| `@cloneequip` | 複製時略過 P點道具、清掉 P點卡槽 |
| `@opoint add`／`set` 調高（`線上積分.txt`） | 停用（只可查詢／扣除／調低） |
| `@consign add`／`set` 調高（`寄賣所.txt`，已停用檔，防 `@loadnpc` 載入） | 停用 |

P點道具清單：39116 線上積分轉蛋、39131 月圓中秋限定禮盒、39168～39171 商城點數券、39255 新人獎勵箱（2026-10-11 測服起開箱不再直接給點、改 GM 審核，仍留在清單防 GM 自生）、39250 推廣寶石、39123～39128 中秋集字、39129 中秋團圓禮盒。新增會加 P點的道具時，腳本含 `#CASHPOINTS` 會自動被擋；若是用 callfunc 或兌換間接給點，需把 ID 加進 `atcommand_nocash_itemlist[]` 並重編。

待主人決定（尚未處理）：贊助專員 GM 審核入帳、`@midautumn on/spawn`、`@loadnpc` 可載任意檔、`@dpoint`／`@gpoint`（目前不換 P點）。
