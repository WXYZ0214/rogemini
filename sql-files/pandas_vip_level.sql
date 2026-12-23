-- 熊貓模擬器 VIP 等級表
-- 用於記錄每個帳號的 VIP 等級，自動練功系統根據此等級判斷是否允許使用
-- 限時卡欄位見 vip_temp_expire.sql（vip_base_level / vip_expire）

CREATE TABLE IF NOT EXISTS `pandas_vip_level` (
  `account_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `vip_level` TINYINT UNSIGNED NOT NULL DEFAULT 1,
  `vip_base_level` TINYINT UNSIGNED NOT NULL DEFAULT 1 COMMENT '終生／到期回到的等級（最低1）',
  `vip_expire` INT UNSIGNED NULL DEFAULT NULL COMMENT 'Unix 到期時間；NULL=無限時（純終生）',
  PRIMARY KEY (`account_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
