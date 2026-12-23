# 每日抽獎 Bot 模組（測服／待上線）

本目錄是**開發副本**，還沒併入桌面「dc機器人」，也**不要**用正式 Token 啟動，以免跟正在跑的 freero 搶連線或誤發公告。

## 已完成
- 機率已改為方案 B：`rand(1,10000)`；三個頭獎各 0.1%、100P 1%、其餘 7 件時效神器合計 4%（約 0.57%/件）、補給約 94.7%。
- 
- `lottery.js`：報名日計算（台北時間，20:00 前算今天）、rand(1,1000) 開獎、防重抽。
- 斜線指令名稱：`/每日抽獎`（需先 `/綁定`）。
- 正式上線時，把 `lottery.js` 併入 `dc機器人\bot.js`：
  1. `cmds` 陣列加 `new SlashCommandBuilder().setName('每日抽獎').setDescription('報名今晚 20:00（台北時間）的每日抽獎（需先綁定遊戲帳號）')`
  2. `interactionCreate` 處理 `每日抽獎`：呼叫 `enter()`，未綁定／已報名／成功都用 ephemeral 回覆。
  3. `ready` 裡加 `setInterval`（30～60 秒）看台北時間，≥20:00 則 `runDraw()`；若 `announced=0` 再發文，失敗只重發不重抽。
  4. 測服 map 連的是 **127.0.0.1:3308**（rotest／ragnarok）。正式服是 **3306**。上正式前要在 3306 再建一次表（SQL 見 `抽獎研究\lottery_tables.sql`），**不要**假設兩套資料庫是同一個。
  5. 公告頻道：閒聊茶廳；有頭獎再發最新公告。文案先給老闆過目。不要用 DROP_CHANNEL_ID。

## 驗證
- 離線機率模擬：同資料夾 `simulate_odds.py`（100 萬次）。
- 測服遊戲內：GM `@lotterytest album|necklace|belt|p|supply` 後找普隆德拉 167,165「每日抽獎領獎員」。
- 測服需先 `@reloaditemdb`（或重開測服 map）載入 39631～39639，再 `@loadnpc npc/custom/每日抽獎領獎.txt`。不要對正式服下這些指令。
