-- BUG之王波妞膜拜：每 IP 每天限一次
-- 新裝：直接 CREATE

CREATE TABLE IF NOT EXISTS `rank_worship` (
  `ip` VARCHAR(45) NOT NULL COMMENT '玩家 IP（IPv4/IPv6）',
  `worship_ymd` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '最後膜拜日期 YYYYMMDD',
  PRIMARY KEY (`ip`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='BUG之王波妞膜拜（每 IP 每日一次）';
