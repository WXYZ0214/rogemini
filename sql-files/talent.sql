-- 天賦系統（Talent）網頁方案：SQL 為唯一真相
-- 遊戲端 npc/custom/天賦系統.txt 登入時讀回角色變數；網頁端 C:\xampp\htdocs\talent\ 讀寫同一份
-- 匯入（ragnarok 庫；只建新表、不動既有資料，可重複執行）：
--   C:\xampp\mysql\bin\mysql.exe --host=127.0.0.1 --user=<帳號> --password ragnarok < sql-files\talent.sql
--   或 phpMyAdmin 選 ragnarok → 匯入本檔

-- 已學節點（不含 root）
CREATE TABLE IF NOT EXISTS `talent_data` (
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `node_id` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`char_id`, `node_id`),
  KEY `char_id` (`char_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 點數：sp = 可用、spent = 已用（洗點全額返還）
CREATE TABLE IF NOT EXISTS `talent_points` (
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `sp` INT NOT NULL DEFAULT 0,
  `spent` INT NOT NULL DEFAULT 0,
  `reset_credit` INT NOT NULL DEFAULT 1 COMMENT '免費洗點剩餘次數（用完後遊戲內付費：已用點數x10000 Zeny）',
  PRIMARY KEY (`char_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
-- 2026-10-09 加欄位（舊庫升級用；已執行過會報 Duplicate column，可忽略）：
-- ALTER TABLE `talent_points` ADD COLUMN `reset_credit` INT NOT NULL DEFAULT 1 AFTER `spent`;

-- 三轉技能格（slot 1～3；點亮天賦樹技能格節點後才可選技能；選了 = Lv1，升級花的天賦點計入 talent_points.spent；洗點時整批刪除）
CREATE TABLE IF NOT EXISTS `talent_skill` (
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `slot` TINYINT UNSIGNED NOT NULL DEFAULT 0,
  `skill_id` SMALLINT UNSIGNED NOT NULL DEFAULT 0,
  `skill_lv` TINYINT UNSIGNED NOT NULL DEFAULT 1,
  PRIMARY KEY (`char_id`, `slot`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 一次性網頁登入憑證（@talent web 產生；expire 為 unix 秒；used 0/1）
CREATE TABLE IF NOT EXISTS `talent_token` (
  `token` VARCHAR(64) NOT NULL,
  `account_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `char_name` VARCHAR(30) NOT NULL DEFAULT '',
  `expire` INT UNSIGNED NOT NULL DEFAULT 0,
  `used` TINYINT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`token`),
  KEY `char_id` (`char_id`),
  KEY `expire` (`expire`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 網頁改過天賦的角色（ts 為 unix 秒）；TalentCore 每 3 秒讀取，在線就自動套用後刪除
CREATE TABLE IF NOT EXISTS `talent_dirty` (
  `char_id` INT UNSIGNED NOT NULL DEFAULT 0,
  `ts` INT UNSIGNED NOT NULL DEFAULT 0,
  PRIMARY KEY (`char_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
