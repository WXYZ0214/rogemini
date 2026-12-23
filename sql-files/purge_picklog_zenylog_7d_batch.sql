-- =============================================================================
-- picklog / zenylog：超過 7 天「分批 DELETE」（MyISAM 避長鎖）
-- 建立日：2026-11-18
-- 取代：ev_purge_picklog_7d / ev_purge_zenylog_7d 內「一次大 DELETE」
--
-- 參數：
--   每批 LIMIT 5000
--   批間 SLEEP 0.1 秒
--   單次最多 2000 批（≈ 1000 萬列／表／日；落後量大時隔日續清）
-- 時間：維持每天 04:00
-- =============================================================================

SET GLOBAL event_scheduler = ON;

DROP PROCEDURE IF EXISTS sp_purge_picklog_7d_batch;
DROP PROCEDURE IF EXISTS sp_purge_zenylog_7d_batch;

DELIMITER //

CREATE PROCEDURE sp_purge_picklog_7d_batch()
BEGIN
  DECLARE v_affected INT DEFAULT 1;
  DECLARE v_loops INT DEFAULT 0;
  DECLARE v_max_loops INT DEFAULT 2000;
  DECLARE v_cutoff DATETIME;

  SET v_cutoff = NOW() - INTERVAL 7 DAY;

  WHILE v_affected > 0 AND v_loops < v_max_loops DO
    DELETE FROM picklog
    WHERE time < v_cutoff
    LIMIT 5000;
    SET v_affected = ROW_COUNT();
    SET v_loops = v_loops + 1;
    IF v_affected > 0 THEN
      DO SLEEP(0.1);
    END IF;
  END WHILE;
END//

CREATE PROCEDURE sp_purge_zenylog_7d_batch()
BEGIN
  DECLARE v_affected INT DEFAULT 1;
  DECLARE v_loops INT DEFAULT 0;
  DECLARE v_max_loops INT DEFAULT 2000;
  DECLARE v_cutoff DATETIME;

  SET v_cutoff = NOW() - INTERVAL 7 DAY;

  WHILE v_affected > 0 AND v_loops < v_max_loops DO
    DELETE FROM zenylog
    WHERE time < v_cutoff
    LIMIT 5000;
    SET v_affected = ROW_COUNT();
    SET v_loops = v_loops + 1;
    IF v_affected > 0 THEN
      DO SLEEP(0.1);
    END IF;
  END WHILE;
END//

DELIMITER ;

DROP EVENT IF EXISTS ev_purge_picklog_7d;
DROP EVENT IF EXISTS ev_purge_zenylog_7d;

CREATE EVENT ev_purge_picklog_7d
ON SCHEDULE EVERY 1 DAY
STARTS '2026-09-08 04:00:00'
ON COMPLETION NOT PRESERVE
ENABLE
DO CALL sp_purge_picklog_7d_batch();

CREATE EVENT ev_purge_zenylog_7d
ON SCHEDULE EVERY 1 DAY
STARTS '2026-09-08 04:00:00'
ON COMPLETION NOT PRESERVE
ENABLE
DO CALL sp_purge_zenylog_7d_batch();

-- 確認：
-- SHOW CREATE PROCEDURE sp_purge_picklog_7d_batch;
-- SHOW CREATE PROCEDURE sp_purge_zenylog_7d_batch;
-- SHOW CREATE EVENT ev_purge_picklog_7d;
-- SHOW CREATE EVENT ev_purge_zenylog_7d;
-- SHOW EVENTS FROM ragnarok WHERE Name LIKE 'ev_purge_%';
