-- picklog archive helper (run on maintenance / from backup copy, NOT heavy against live 3306 while analyzing)
-- Usage idea:
--   1) Optionally CREATE TABLE picklog_archive LIKE picklog;
--   2) INSERT...SELECT by id range (<=20000 per batch) for rows older than N days
--   3) DELETE same id range
-- Keep enable_logs trade/mail/npc bits; log_filter 4080 already drops heal/etc/usable spam.

-- Example batch (adjust @min_id / cutoff):
-- SET @cutoff = UNIX_TIMESTAMP(DATE_SUB(NOW(), INTERVAL 7 DAY));
-- NOTE: picklog.time is DATETIME in this schema — use time < DATE_SUB(NOW(), INTERVAL 7 DAY)

-- SELECT MIN(id), MAX(id) FROM picklog WHERE time < DATE_SUB(NOW(), INTERVAL 7 DAY);
-- Then loop:
-- INSERT INTO picklog_archive SELECT * FROM picklog WHERE id >= @a AND id < @a+20000 AND time < DATE_SUB(NOW(), INTERVAL 7 DAY);
-- DELETE FROM picklog WHERE id >= @a AND id < @a+20000 AND time < DATE_SUB(NOW(), INTERVAL 7 DAY);
-- SLEEP 1;

SELECT 'see comments in sql-files/picklog_archive_template.sql' AS note;