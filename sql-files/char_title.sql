-- 角色已擁有稱號清單（裝備欄切換／稱號簿用）
-- 與 char.title_id（目前顯示的那一個）分開

CREATE TABLE IF NOT EXISTS `char_title` (
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `title_id` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`char_id`, `title_id`),
  KEY `char_id` (`char_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
