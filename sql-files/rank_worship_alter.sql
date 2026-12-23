-- 自舊版大富豪膜拜表精簡為僅 IP（保留已膜拜紀錄）
-- 若 DROP COLUMN 報錯「欄位不存在」可略過該行

ALTER TABLE `rank_worship` DROP INDEX `idx_account`;
ALTER TABLE `rank_worship` DROP INDEX `idx_worship_time`;
ALTER TABLE `rank_worship` DROP COLUMN `account_id`;
ALTER TABLE `rank_worship` DROP COLUMN `char_id`;
ALTER TABLE `rank_worship` DROP COLUMN `char_name`;
ALTER TABLE `rank_worship` DROP COLUMN `worship_time`;
