-- 自「每 IP 僅一次」升級為「每 IP 每日一次」
-- 若欄位已存在可略過 ADD COLUMN 那行

ALTER TABLE `rank_worship`
  ADD COLUMN `worship_ymd` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '最後膜拜日期 YYYYMMDD' AFTER `ip`;
