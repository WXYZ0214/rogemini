-- ============================================================
-- 贊助累積總額／階段獎勵領取紀錄
-- 與 donate_claim 共用 ragnarok；測服執行一次即可（開服同庫）
-- 2026-09-10
-- ============================================================

CREATE TABLE IF NOT EXISTS `donate_total` (
  `account_id` INT(11) UNSIGNED NOT NULL COMMENT '帳號',
  `total_amount` INT(11) NOT NULL DEFAULT 0 COMMENT '累積已通過金額(TWD)',
  `updated_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`account_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='贊助累積總額';

CREATE TABLE IF NOT EXISTS `donate_tier_claim` (
  `account_id` INT(11) UNSIGNED NOT NULL COMMENT '帳號',
  `tier` INT(11) NOT NULL COMMENT '門檻 6000/10000/20000',
  `claimed_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`account_id`, `tier`),
  KEY `idx_tier` (`tier`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='贊助階段獎勵已領';

-- 一次性回填：以已通過訂單 SUM 覆寫累積（可重複執行，結果與 SUM 一致）
INSERT INTO `donate_total` (`account_id`, `total_amount`)
SELECT `account_id`, SUM(`amount_twd`)
FROM `donate_claim`
WHERE `status` = 'approved'
GROUP BY `account_id`
ON DUPLICATE KEY UPDATE `total_amount` = VALUES(`total_amount`);
