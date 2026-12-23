-- =============================================================================
-- 日誌保留：GM／交易／指令給予長期留；其餘 picklog／zenylog 只留 3 天
-- 資料庫：ragnarok（測服 Pandas 與正式 開服 共用同一 MySQL）
-- 建立日：2026-09-22
-- 取代：ev_purge_picklog_7d / ev_purge_zenylog_7d（舊版「全刪超過 7 天」）
--
-- 【picklog / zenylog 長期保留的 type】
--   A = Admin（@item／@item2／@itemall／@itemmap 等指令創造／刪除）
--   T = Trade（玩家交易）
--   V = Vending（露天商店）
--   B = Buying Store（採購商店）
--   E = Mail（郵件附件；視為道具轉移）
--   I = Auction（拍賣）
--
-- 【會被清掉（超過 3 天）】
--   P/M/L/S/N/C/O/R/G/D/U/X/$/F/Y/Z/Q/H/J/W/0/1/2/3 等其餘類型
--
-- 【不動】
--   atcommandlog（整表長期保留；指令文字紀錄）
--   gm_tool_log（自訂 GM／贊助工具）
--   cashlog / loginlog / feedinglog / npclog（本檔不處理；見 日誌保留策略.md）
--
-- 用法（建議先跑 PowerShell dry-run）：
--   powershell -File tools\purge_player_logs_3d.ps1
--   powershell -File tools\purge_player_logs_3d.ps1 -ApplyEvents
--   mysql ... ragnarok < sql-files/purge_logs_keep_gm_trade_3d.sql
--
-- 注意：
-- 1. 需 event_scheduler=ON
-- 2. 套用 EVENT = 測服＋正式同時生效（共用 DB）
-- 3. 首次落後量大時請用 tools\purge_player_logs_3d.ps1 -ExecuteNow 分批追上
-- 4. EVENT 每小時各刪最多 50 萬列，避免單次長鎖
-- =============================================================================

SET GLOBAL event_scheduler = ON;

-- 移除舊「全刪 7 天」事件（會誤刪 A/T 等長期應留資料）
DROP EVENT IF EXISTS ev_purge_picklog_7d;
DROP EVENT IF EXISTS ev_purge_zenylog_7d;
DROP EVENT IF EXISTS ev_purge_picklog_3d_keep_trade;
DROP EVENT IF EXISTS ev_purge_zenylog_3d_keep_trade;

-- 每小時分批刪（單次最多 50 萬列）
CREATE EVENT ev_purge_picklog_3d_keep_trade
ON SCHEDULE EVERY 1 HOUR
STARTS (TIMESTAMP(CURRENT_DATE) + INTERVAL 1 DAY + INTERVAL 4 HOUR + INTERVAL 10 MINUTE)
DO
  DELETE FROM picklog
  WHERE time < (NOW() - INTERVAL 3 DAY)
    AND type NOT IN ('A','T','V','B','E','I')
  LIMIT 500000;

CREATE EVENT ev_purge_zenylog_3d_keep_trade
ON SCHEDULE EVERY 1 HOUR
STARTS (TIMESTAMP(CURRENT_DATE) + INTERVAL 1 DAY + INTERVAL 4 HOUR + INTERVAL 20 MINUTE)
DO
  DELETE FROM zenylog
  WHERE time < (NOW() - INTERVAL 3 DAY)
    AND type NOT IN ('A','T','V','B','E','I')
  LIMIT 500000;

-- 確認：
-- SHOW EVENTS FROM ragnarok WHERE Name LIKE 'ev_purge_%';
-- SELECT @@event_scheduler;
