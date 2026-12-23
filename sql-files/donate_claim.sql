-- ============================================================
-- 贊助專員／儲值申請審核
-- 測服執行；開服與 Pandas 共用 ragnarok DB → 結構會兩邊可見
-- 2026-09-10
-- ============================================================

CREATE TABLE IF NOT EXISTS `donate_claim` (
  `id` INT(11) UNSIGNED NOT NULL AUTO_INCREMENT,
  `account_id` INT(11) UNSIGNED NOT NULL COMMENT '申請帳號',
  `char_id` INT(11) UNSIGNED NOT NULL COMMENT '申請角色',
  `char_name` VARCHAR(30) NOT NULL DEFAULT '' COMMENT '角色名快照',
  `userid` VARCHAR(23) NOT NULL DEFAULT '' COMMENT 'login.userid',
  `amount_twd` INT(11) NOT NULL COMMENT '贊助金額(新台幣)',
  `points` INT(11) NOT NULL DEFAULT 0 COMMENT '通過時入帳點數',
  `channel` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '贊助管道',
  `ref_code` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '單號或末三碼',
  `status` ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
  `reject_reason` VARCHAR(128) NOT NULL DEFAULT '',
  `gm_aid` INT(11) UNSIGNED NOT NULL DEFAULT 0,
  `gm_name` VARCHAR(30) NOT NULL DEFAULT '',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `reviewed_at` DATETIME NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_status_created` (`status`, `created_at`),
  KEY `idx_aid_status` (`account_id`, `status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='贊助申請審核';
