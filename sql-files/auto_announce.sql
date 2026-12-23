-- 自動公告機：公告內容持久化（間隔用 mapreg $auto_ann_interval）
-- 連線 codepage 為 big5；msg 用 VARBINARY 原樣保存客戶端 Big5 位元組
-- （若用 latin1／utf8，SET NAMES big5 寫入時中文會被轉成 '?'）
-- 執行一次：mysql -u ... ragnarok < sql-files/auto_announce.sql
-- （或於 phpMyAdmin／HeidiSQL 對 ragnarok 資料庫執行本檔）
-- 若表已存在且為 latin1：改執行 sql-files/auto_announce_fix_binary.sql

CREATE TABLE IF NOT EXISTS `auto_announce` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `msg` VARBINARY(200) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=latin1 COMMENT='自動公告機輪播內容';
