-- 每週爬塔（npc/custom/每週爬塔.txt）排行資料表
-- 由主人自行匯入 ragnarok 資料庫（只建新表、不動既有資料；可重複執行）
-- 測服與正式共用同一個資料庫，匯入一次兩邊都能用；沒有這三張表時，爬塔入口不開放

-- 每週排行：每個角色每週一筆（只在挑戰結算、刷新本週紀錄時寫入）
CREATE TABLE IF NOT EXISTS `weekly_tower_rank` (
  `week` int(10) unsigned NOT NULL COMMENT '該週週一日期 YYYYMMDD',
  `char_id` int(10) unsigned NOT NULL,
  `account_id` int(10) unsigned NOT NULL DEFAULT 0,
  `floors` smallint(5) unsigned NOT NULL DEFAULT 0 COMMENT '清除層數',
  `ms` int(10) unsigned NOT NULL DEFAULT 0 COMMENT '用時（毫秒，第 1 層開始到最後一次清層）',
  `party` tinyint(3) unsigned NOT NULL DEFAULT 0 COMMENT '1=組隊成績',
  `updated` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`week`,`char_id`),
  KEY `rank_order` (`week`,`floors`,`ms`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

-- 本週狀態：目前週代碼與詞綴；換週時腳本用 UPDATE ... WHERE week=舊值 搶結算權（兩台伺服器只會有一台寄獎）
CREATE TABLE IF NOT EXISTS `weekly_tower_state` (
  `id` tinyint(3) unsigned NOT NULL,
  `week` int(10) unsigned NOT NULL DEFAULT 0,
  `afx1` tinyint(3) unsigned NOT NULL DEFAULT 0 COMMENT '1狂暴 2堅韌 3迅捷 4分裂 5時間壓力 6禁藥',
  `afx2` tinyint(3) unsigned NOT NULL DEFAULT 0,
  `settled` datetime DEFAULT NULL COMMENT '最後一次換週時間',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;

INSERT IGNORE INTO `weekly_tower_state` (`id`,`week`,`afx1`,`afx2`) VALUES (1,0,0,0);

-- 週排行獎勵紀錄（查帳用：哪一週、誰、第幾名、寄了什麼）
CREATE TABLE IF NOT EXISTS `weekly_tower_reward` (
  `week` int(10) unsigned NOT NULL,
  `char_id` int(10) unsigned NOT NULL,
  `place` tinyint(3) unsigned NOT NULL COMMENT '名次',
  `floors` smallint(5) unsigned NOT NULL DEFAULT 0,
  `ms` int(10) unsigned NOT NULL DEFAULT 0,
  `gacha` smallint(5) unsigned NOT NULL DEFAULT 0 COMMENT '遊戲轉蛋 39084 數量',
  `zeny` int(10) unsigned NOT NULL DEFAULT 0,
  `talent` smallint(5) unsigned NOT NULL DEFAULT 0 COMMENT '天賦點',
  `sent` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`week`,`char_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci;
