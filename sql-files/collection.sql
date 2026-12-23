-- 典藏系統（收藏系統）資料表（2026-10-11）
-- 腳本：npc/custom/典藏系統.txt（OnInit 也會 CREATE TABLE IF NOT EXISTS，兩邊定義必須一致）
-- 以帳號為單位；只新增本功能的表，不動既有表。可重複執行。
--   python tools\db.py sql-files\collection.sql

-- 服飾典藏：每帳號每個服飾道具 ID 一列（同款只算一件）
CREATE TABLE IF NOT EXISTS `collection_costume` (
  `account_id` INT UNSIGNED NOT NULL,
  `item_id` INT UNSIGNED NOT NULL,
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '放入的角色',
  `add_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`account_id`,`item_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 卡片典藏：每帳號每張卡累積張數（上限 40，由腳本與 LEAST() 控制）
CREATE TABLE IF NOT EXISTS `collection_card` (
  `account_id` INT UNSIGNED NOT NULL,
  `card_id` INT UNSIGNED NOT NULL,
  `amount` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `update_time` DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`account_id`,`card_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
