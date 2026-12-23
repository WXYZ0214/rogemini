-- 每週世界首領：給 Discord 機器人讀的事件紀錄（npc/custom/每週世界首領.txt 寫入，dc機器人 bot.js 讀取）
-- 每次活動最多 2 筆（出現＋打倒／逃走）；腳本只在 OnInit 偵測到此表存在才會寫
-- 匯入後：測服／正式各 @reloadnpcfile npc/custom/每週世界首領.txt 讓腳本重新偵測
CREATE TABLE IF NOT EXISTS `worldboss_event` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `created_at` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `srv` TINYINT NOT NULL DEFAULT 0 COMMENT '0=正式 1=測服',
  `test` TINYINT NOT NULL DEFAULT 0 COMMENT '1=GM 測試場（不發獎）',
  `kind` TINYINT NOT NULL COMMENT '1=出現 2=打倒 3=逃走',
  `map` VARCHAR(16) NOT NULL DEFAULT '',
  `x` SMALLINT NOT NULL DEFAULT 0,
  `y` SMALLINT NOT NULL DEFAULT 0,
  `minutes` SMALLINT NOT NULL DEFAULT 0,
  `players` INT NOT NULL DEFAULT 0,
  `cid1` INT NOT NULL DEFAULT 0,
  `dmg1` BIGINT NOT NULL DEFAULT 0,
  `cid2` INT NOT NULL DEFAULT 0,
  `dmg2` BIGINT NOT NULL DEFAULT 0,
  `cid3` INT NOT NULL DEFAULT 0,
  `dmg3` BIGINT NOT NULL DEFAULT 0,
  `last_cid` INT NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
