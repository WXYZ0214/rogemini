-- =============================================================================
-- atcommandlog / loginlog / cashlog / npclog：超過 7 天分批 DELETE
-- 建立日：2026-12-08（主人要求與 picklog／zenylog 同為一周）
--
-- 參數（與 purge_picklog_zenylog_7d_batch.sql 對齊）：
--   每批 LIMIT 5000
--   批間 SLEEP 0.1 秒
--   每表單次最多 2000 批
-- 時間：每天 04:30（避開 04:00 pick／zeny）
-- =============================================================================

SET GLOBAL event_scheduler = ON;

DROP PROCEDURE IF EXISTS sp_purge_misc_logs_7d_batch;
DROP EVENT IF EXISTS ev_purge_misc_logs_7d;

DELIMITER //

CREATE PROCEDURE sp_purge_misc_logs_7d_batch()
BEGIN
  DECLARE v_affected INT DEFAULT 1;
  DECLARE v_loops INT DEFAULT 0;
  DECLARE v_max_loops INT DEFAULT 2000;
  DECLARE v_cutoff DATETIME;

  SET v_cutoff = NOW() - INTERVAL 7 DAY;

  -- atcommandlog（欄位 atcommand_date）
  SET v_affected = 1;
  SET v_loops = 0;
  WHILE v_affected > 0 AND v_loops < v_max_loops DO
    DELETE FROM atcommandlog
    WHERE atcommand_date < v_cutoff
    LIMIT 5000;
    SET v_affected = ROW_COUNT();
    SET v_loops = v_loops + 1;
    IF v_affected > 0 THEN
      DO SLEEP(0.1);
    END IF;
  END WHILE;

  -- loginlog（欄位 time）
  SET v_affected = 1;
  SET v_loops = 0;
  WHILE v_affected > 0 AND v_loops < v_max_loops DO
    DELETE FROM loginlog
    WHERE time < v_cutoff
    LIMIT 5000;
    SET v_affected = ROW_COUNT();
    SET v_loops = v_loops + 1;
    IF v_affected > 0 THEN
      DO SLEEP(0.1);
    END IF;
  END WHILE;

  -- cashlog（欄位 time）
  SET v_affected = 1;
  SET v_loops = 0;
  WHILE v_affected > 0 AND v_loops < v_max_loops DO
    DELETE FROM cashlog
    WHERE time < v_cutoff
    LIMIT 5000;
    SET v_affected = ROW_COUNT();
    SET v_loops = v_loops + 1;
    IF v_affected > 0 THEN
      DO SLEEP(0.1);
    END IF;
  END WHILE;

  -- npclog（欄位 npc_date）
  SET v_affected = 1;
  SET v_loops = 0;
  WHILE v_affected > 0 AND v_loops < v_max_loops DO
    DELETE FROM npclog
    WHERE npc_date < v_cutoff
    LIMIT 5000;
    SET v_affected = ROW_COUNT();
    SET v_loops = v_loops + 1;
    IF v_affected > 0 THEN
      DO SLEEP(0.1);
    END IF;
  END WHILE;
END//

DELIMITER ;

CREATE EVENT ev_purge_misc_logs_7d
ON SCHEDULE EVERY 1 DAY
STARTS '2026-12-09 04:30:00'
ON COMPLETION NOT PRESERVE
ENABLE
DO CALL sp_purge_misc_logs_7d_batch();

-- 確認：
-- SHOW CREATE PROCEDURE sp_purge_misc_logs_7d_batch;
-- SHOW CREATE EVENT ev_purge_misc_logs_7d;
-- SHOW EVENTS FROM ragnarok WHERE Name LIKE 'ev_purge%';
