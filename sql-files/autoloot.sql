-- 自動拾取設定持久化
-- 用於記錄每個角色的自動拾取設定，登入時自動恢復

-- 拾取設定主表（一個角色一行）
CREATE TABLE IF NOT EXISTS `autoloot_config` (
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '角色ID',
  `autoloot_rate` SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '掉率拾取(0=關閉, 1~10000=百分比)',
  `autoloottype` SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '類型拾取 bitmask',
  PRIMARY KEY (`char_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='自動拾取設定主表';

-- 指定道具清單（一個道具一行，最多 10 個）
CREATE TABLE IF NOT EXISTS `autoloot_items` (
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '角色ID',
  `item_id` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '道具ID',
  `slot` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '槽位(0~9)',
  PRIMARY KEY (`char_id`, `item_id`),
  KEY `char_id` (`char_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='自動拾取指定道具清單';
