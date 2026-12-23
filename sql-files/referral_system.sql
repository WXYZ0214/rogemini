-- ============================================================
-- 介紹獎勵／引薦禮（referral）
-- 測服執行；開服與 Pandas 共用 ragnarok DB → 結構會兩邊可見
-- 2026-09-10
-- ============================================================

CREATE TABLE IF NOT EXISTS `referral_bind` (
  `invitee_aid` INT(11) UNSIGNED NOT NULL COMMENT '被介紹人帳號',
  `referrer_aid` INT(11) UNSIGNED NOT NULL COMMENT '介紹人帳號',
  `invitee_cid` INT(11) UNSIGNED NOT NULL DEFAULT 0 COMMENT '綁定時角色',
  `referrer_cid` INT(11) UNSIGNED NOT NULL DEFAULT 0 COMMENT '介紹人角色(解析用)',
  `bind_ip` VARCHAR(100) NOT NULL DEFAULT '' COMMENT '被介紹人綁定時 IP',
  `referrer_ip` VARCHAR(100) NOT NULL DEFAULT '' COMMENT '介紹人當時 last_ip',
  `bind_mac` VARCHAR(32) NOT NULL DEFAULT '' COMMENT '被介紹人 MAC(可空)',
  `referrer_mac` VARCHAR(32) NOT NULL DEFAULT '' COMMENT '介紹人 MAC(可空)',
  `valid` TINYINT(1) NOT NULL DEFAULT 1 COMMENT '1=有效 0=無效(防刷標記)',
  `bound_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`invitee_aid`),
  KEY `idx_referrer` (`referrer_aid`),
  KEY `idx_valid_ref` (`referrer_aid`, `valid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='介紹關係(帳號級)';

CREATE TABLE IF NOT EXISTS `referral_milestone` (
  `id` INT(11) UNSIGNED NOT NULL AUTO_INCREMENT,
  `referrer_aid` INT(11) UNSIGNED NOT NULL COMMENT '得獎介紹人',
  `invitee_aid` INT(11) UNSIGNED NOT NULL COMMENT '達標的被介紹人',
  `layer` TINYINT(1) NOT NULL COMMENT '1=直推B 2=間推C',
  `reward_item1` INT(11) UNSIGNED NOT NULL DEFAULT 0,
  `reward_amt1` INT(11) NOT NULL DEFAULT 0,
  `reward_item2` INT(11) UNSIGNED NOT NULL DEFAULT 0,
  `reward_amt2` INT(11) NOT NULL DEFAULT 0,
  `mail_cid` INT(11) UNSIGNED NOT NULL DEFAULT 0,
  `paid_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_invitee_layer` (`invitee_aid`, `layer`),
  KEY `idx_ref_week` (`referrer_aid`, `paid_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='達標發獎紀錄';

CREATE TABLE IF NOT EXISTS `referral_cash_log` (
  `id` INT(11) UNSIGNED NOT NULL AUTO_INCREMENT,
  `payer_aid` INT(11) UNSIGNED NOT NULL COMMENT '儲值帳號(B或C)',
  `referrer_aid` INT(11) UNSIGNED NOT NULL COMMENT '抽成對象',
  `layer` TINYINT(1) NOT NULL COMMENT '1=10% 2=3%',
  `base_points` INT(11) NOT NULL COMMENT '本次入帳點數',
  `kickback` INT(11) NOT NULL COMMENT '實際抽成點數',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_payer` (`payer_aid`),
  KEY `idx_ref` (`referrer_aid`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='儲值抽成log';

-- 設備序號方案已作廢；account_device_serial 表若存在可留，業務勿依賴
