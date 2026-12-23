-- 排名道館週排名結算（npc/custom/自由道館.txt）
-- gym_rank_settle：已結算週次（week_key = 該週日 YYYYMMDD），token 用來讓測服／正式只會有一台結算
-- gym_rank_reward：每帳號每週一筆待入帳商城點數，claim_token 非空＝已入帳
CREATE TABLE IF NOT EXISTS `gym_rank_settle` (
  `week_key` int(11) NOT NULL,
  `token` varchar(40) NOT NULL DEFAULT '',
  `settled_at` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`week_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS `gym_rank_reward` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `week_key` int(11) NOT NULL,
  `account_id` int(11) NOT NULL,
  `char_id` int(11) NOT NULL DEFAULT 0,
  `rank` tinyint(3) unsigned NOT NULL DEFAULT 0,
  `cash` int(11) NOT NULL DEFAULT 0,
  `party` varchar(100) NOT NULL DEFAULT '',
  `time` int(11) NOT NULL DEFAULT 0,
  `claim_token` varchar(40) NOT NULL DEFAULT '',
  `claimed_at` int(11) NOT NULL DEFAULT 0,
  `claim_char_id` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  UNIQUE KEY `week_account` (`week_key`,`account_id`),
  KEY `account_claim` (`account_id`,`claim_token`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
