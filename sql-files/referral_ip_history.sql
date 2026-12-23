-- ============================================================
-- 介紹獎勵／引薦禮：帳號 IP 歷史（防刷，只留 7 天）
-- 測服／開服共用 ragnarok DB → 執行一次兩邊可見
-- 2026-09-10
-- ============================================================
-- 設計：同一 account_id + ip 一筆，登入時更新 seen_at（省容量）
-- 腳本於 OnPCLogin 順便 DELETE seen_at < NOW()-7 DAY
-- ============================================================

CREATE TABLE IF NOT EXISTS `referral_ip_history` (
  `account_id` INT(11) UNSIGNED NOT NULL COMMENT '帳號',
  `ip` VARCHAR(100) NOT NULL DEFAULT '' COMMENT '登入 IP',
  `seen_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '最後見到時間',
  PRIMARY KEY (`account_id`, `ip`),
  KEY `idx_seen` (`seen_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='引薦防刷-帳號 IP 歷史(保留7天)';
