-- 假城戰連勝排行（npc/custom/假城戰.txt）
-- 測服 3308／正式 3306 請各匯入一次（可重複執行）
CREATE TABLE IF NOT EXISTS `fakewoe_rank` (
  `char_id` int(10) unsigned NOT NULL,
  `name` varchar(30) NOT NULL DEFAULT '',
  `streak` int(11) NOT NULL DEFAULT 0 COMMENT '目前連勝',
  `breaks` int(11) NOT NULL DEFAULT 0 COMMENT '累積破皇',
  `kills` int(11) NOT NULL DEFAULT 0 COMMENT '累積擊殺',
  `score` int(11) NOT NULL DEFAULT 0 COMMENT 'breaks*100 + kills',
  `last_ts` int(11) NOT NULL DEFAULT 0 COMMENT '最近一場 unix',
  `buff` tinyint(4) NOT NULL DEFAULT 0 COMMENT '1勝+3 / 2敗-3 / 0無',
  PRIMARY KEY (`char_id`),
  KEY `rank_order` (`streak`,`score`,`last_ts`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
