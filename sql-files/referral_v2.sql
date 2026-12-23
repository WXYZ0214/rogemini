-- ============================================================
-- 介紹獎勵／引薦禮 新制（rule_ver=2）資料表變更
-- 2026-11-16；可重複執行（IF NOT EXISTS）
-- 既有綁定自動成為 rule_ver=1（舊制），新綁定由腳本寫入 rule_ver=2
-- ============================================================

ALTER TABLE `referral_bind`
  ADD COLUMN IF NOT EXISTS `rule_ver` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1=舊制 2=新制(2026-11-16)',
  ADD COLUMN IF NOT EXISTS `flag_review` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1=同網段待審',
  ADD COLUMN IF NOT EXISTS `unbind_reason` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '解約原因';

CREATE TABLE IF NOT EXISTS `referral_reward` (
  `id` INT(11) UNSIGNED NOT NULL AUTO_INCREMENT,
  `account_id` INT(11) UNSIGNED NOT NULL COMMENT '領獎帳號',
  `invitee_aid` INT(11) UNSIGNED NOT NULL DEFAULT 0 COMMENT '對應新人(里程碑=0)',
  `kind` TINYINT(1) NOT NULL COMMENT '1=階段 2=里程碑',
  `stage` SMALLINT(5) NOT NULL COMMENT '階段0-3／里程碑人數',
  `role` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '0=新人 1=推薦人',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `claim_after` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '可領時間(第3階段=達標+7天)',
  `claimed_at` DATETIME NULL DEFAULT NULL,
  `claim_cid` INT(11) UNSIGNED NOT NULL DEFAULT 0,
  `void` TINYINT(1) NOT NULL DEFAULT 0 COMMENT '1=作廢(解約)',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_once` (`account_id`,`kind`,`stage`,`invitee_aid`),
  KEY `idx_invitee` (`invitee_aid`),
  KEY `idx_pending` (`account_id`,`claimed_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='引薦禮新制待領/已領獎勵';

CREATE TABLE IF NOT EXISTS `referral_fame` (
  `account_id` INT(11) UNSIGNED NOT NULL,
  `name` VARCHAR(30) NOT NULL DEFAULT '',
  `reached_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`account_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='引薦禮名人堂(20人)';

-- loginlog 依帳號查 30 天 IP 用（原本只有 ip 索引）
ALTER TABLE `loginlog` ADD INDEX IF NOT EXISTS `idx_user_time` (`user`,`time`);
