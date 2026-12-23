-- 封閉測試：正式營運帳號／LINE 登記
-- 同測試帳號（account_id）只能一筆；未來帳號全服唯一
-- GM 查詢請用道具 39021，勿依賴 getgmlevel

CREATE TABLE IF NOT EXISTS `cbt_reward_reg` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `account_id` INT UNSIGNED NOT NULL COMMENT '測試帳號 ID（唯一）',
  `userid` VARCHAR(23) NOT NULL DEFAULT '' COMMENT '測試帳號字串',
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '登記當下角色 ID',
  `char_name` VARCHAR(30) NOT NULL DEFAULT '' COMMENT '登記當下角色名',
  `base_level` SMALLINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '登記當下等級',
  `future_userid` VARCHAR(23) NOT NULL COMMENT '正式營運預計帳號（全服唯一）',
  `line_id` VARCHAR(64) NOT NULL COMMENT 'LINE ID',
  `note` VARCHAR(100) NOT NULL DEFAULT '' COMMENT '玩家備註（選填）',
  `status` TINYINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0未發獎 1已發 2作廢',
  `gm_note` VARCHAR(200) NOT NULL DEFAULT '' COMMENT 'GM 備註',
  `ip` VARCHAR(100) NOT NULL DEFAULT '' COMMENT '登記／最後修改時 IP',
  `created_at` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '建立時間 unix',
  `updated_at` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '最後修改 unix（改資料冷卻用）',
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_account_id` (`account_id`),
  UNIQUE KEY `uk_future_userid` (`future_userid`),
  KEY `idx_line_id` (`line_id`),
  KEY `idx_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='封閉測試正式帳號／LINE 登記';

-- GM 道具操作稽核（未來所有 GM 道具共用）
CREATE TABLE IF NOT EXISTS `gm_tool_log` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `account_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `char_name` VARCHAR(30) NOT NULL DEFAULT '',
  `item_id` INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '觸發的 GM 道具 ID',
  `action` VARCHAR(64) NOT NULL DEFAULT '' COMMENT '動作代碼',
  `detail` VARCHAR(255) NOT NULL DEFAULT '' COMMENT '補充說明',
  `ip` VARCHAR(100) NOT NULL DEFAULT '',
  `created_at` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_account` (`account_id`),
  KEY `idx_item` (`item_id`),
  KEY `idx_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='GM 道具操作稽核';
