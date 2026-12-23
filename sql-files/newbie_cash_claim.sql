-- ============================================================
-- 新人獎勵人工審核申請（150 P點＋300萬 Zeny；npc/custom/新人獎勵.txt）
-- 流程：開新人獎勵箱 → 玩家輸入 Discord 名稱送出（pending）
--       → GM（getgmlevel() > 98）在新人獎勵專員審核，通過才入帳 #CASHPOINTS
--         與 300 萬 Zeny（僅 elig detail 含 zeny= 的新制開箱；舊制不重發 Zeny）
-- 每帳號只能有一筆 pending／approved；rejected 可重送（新增一列）
-- 測服／正式共用 ragnarok DB，建一次兩邊可用
-- 2026-10-11；2026-10-17 加註 Zeny 同審
-- ============================================================

CREATE TABLE IF NOT EXISTS `newbie_cash_claim` (
  `id` INT(11) UNSIGNED NOT NULL AUTO_INCREMENT,
  `account_id` INT(11) UNSIGNED NOT NULL COMMENT '申請帳號',
  `char_id` INT(11) UNSIGNED NOT NULL DEFAULT 0 COMMENT '申請角色',
  `char_name` VARCHAR(30) NOT NULL DEFAULT '' COMMENT '角色名快照',
  `dc_name` VARCHAR(64) NOT NULL DEFAULT '' COMMENT 'Discord 名稱（已去前後空白）',
  `ip` VARCHAR(100) NOT NULL DEFAULT '' COMMENT '申請時 IP',
  `points` INT(11) NOT NULL DEFAULT 150 COMMENT '通過時入帳點數',
  `status` ENUM('pending','approved','rejected') NOT NULL DEFAULT 'pending',
  `reject_reason` VARCHAR(128) NOT NULL DEFAULT '' COMMENT '駁回原因',
  `gm_aid` INT(11) UNSIGNED NOT NULL DEFAULT 0 COMMENT '審核 GM 帳號',
  `gm_name` VARCHAR(30) NOT NULL DEFAULT '' COMMENT '審核 GM 角色名',
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `reviewed_at` DATETIME NULL DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_account_id` (`account_id`, `status`),
  KEY `idx_dc_name` (`dc_name`),
  KEY `idx_status` (`status`, `id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci COMMENT='新人獎勵審核申請（P點＋Zeny）';
