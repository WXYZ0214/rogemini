-- ============================================================
-- 帳號設備序號 —— 介紹獎勵「序號方案」已作廢（2026-09-10）
-- 本表可保留；NPC／更新器／API 不再使用。勿再依賴此表做防刷。
-- （歷史）一序號只能綁一個帳號（UNIQUE device_serial）
-- 一帳號一列（PK account_id）
-- 測服執行；與開服共用 ragnarok DB
-- 2026-09-10
-- ============================================================

CREATE TABLE IF NOT EXISTS `account_device_serial` (
  `account_id` INT(11) UNSIGNED NOT NULL COMMENT '遊戲帳號',
  `device_serial` VARCHAR(128) NOT NULL COMMENT '更新器讀取的設備／硬碟序號',
  `bound_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '首次綁定時間',
  `bound_via` VARCHAR(32) NOT NULL DEFAULT 'updater' COMMENT '來源：updater／gm／api',
  `last_seen_at` DATETIME NULL DEFAULT NULL COMMENT '更新器最後回報',
  PRIMARY KEY (`account_id`),
  UNIQUE KEY `uk_device_serial` (`device_serial`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='帳號設備序號(一序號一帳)';
