-- 熊貓模擬器 VIP 經驗值表
-- 記錄每個帳號的 VIP 經驗值和每日任務狀態
-- VIP 1→2 需 300 點, VIP 2→3 需 1500 點, VIP 3 為任務上限

CREATE TABLE IF NOT EXISTS `pandas_vip_exp` (
  `account_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `vip_exp` INT UNSIGNED NOT NULL DEFAULT 0,
  `daily_quest_date` DATE NULL DEFAULT NULL,
  `daily_quest_kills` INT UNSIGNED NOT NULL DEFAULT 0,
  `quest_type` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0=無 1=打怪 2=蒐集',
  `quest_target` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '怪物ID或道具ID',
  `quest_required` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '所需數量',
  `quest_progress` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '目前進度',
  PRIMARY KEY (`account_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
