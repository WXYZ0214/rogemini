-- ============================================================
-- 贊助分帳結清紀錄（主人／會計）
-- 與 donate_claim 搭配；區間通過金額手動記入雙方份額
-- 測服／開服共用 ragnarok DB → 執行一次即可
-- 2026-09-10
-- ============================================================

CREATE TABLE IF NOT EXISTS `sponsor_settlement` (
  `id` INT(11) UNSIGNED NOT NULL AUTO_INCREMENT,
  `date_from` INT(11) NOT NULL COMMENT '起日 YYYYMMDD',
  `date_to` INT(11) NOT NULL COMMENT '訖日 YYYYMMDD',
  `approved_count` INT(11) NOT NULL DEFAULT 0 COMMENT '區間通過筆數',
  `total_twd` INT(11) NOT NULL DEFAULT 0 COMMENT '區間通過總額(元)',
  `owner_share` INT(11) NOT NULL DEFAULT 0 COMMENT '主人份(元)',
  `accountant_share` INT(11) NOT NULL DEFAULT 0 COMMENT '會計份(元)',
  `settled` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '0未結清 1已結清',
  `note` VARCHAR(255) NOT NULL DEFAULT '' COMMENT '備註',
  `gm_aid` INT(11) UNSIGNED NOT NULL DEFAULT 0,
  `gm_name` VARCHAR(30) NOT NULL DEFAULT '',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `settled_at` DATETIME NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_dates` (`date_from`, `date_to`),
  KEY `idx_settled` (`settled`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='贊助代收分帳結清';
