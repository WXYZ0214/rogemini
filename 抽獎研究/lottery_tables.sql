
CREATE TABLE IF NOT EXISTS lottery_entry (
  id INT NOT NULL AUTO_INCREMENT,
  draw_date DATE NOT NULL,
  discord_id VARCHAR(32) NOT NULL,
  account_id INT NOT NULL,
  entered_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (id),
  UNIQUE KEY uk_discord_date (discord_id, draw_date),
  UNIQUE KEY uk_account_date (account_id, draw_date)
) ENGINE=InnoDB DEFAULT CHARSET=big5 COLLATE=big5_chinese_ci;

CREATE TABLE IF NOT EXISTS lottery_result (
  id INT NOT NULL AUTO_INCREMENT,
  draw_date DATE NOT NULL,
  discord_id VARCHAR(32) NOT NULL,
  account_id INT NOT NULL,
  prize_tier TINYINT NOT NULL,
  prize_item INT NOT NULL DEFAULT 0,
  prize_qty INT NOT NULL DEFAULT 1,
  prize_name VARCHAR(64) NOT NULL DEFAULT '',
  rolled_at DATETIME DEFAULT NULL,
  claimed TINYINT NOT NULL DEFAULT 0,
  claimed_at DATETIME DEFAULT NULL,
  claimed_char_id INT DEFAULT NULL,
  PRIMARY KEY (id),
  KEY idx_account_claimed (account_id, claimed),
  KEY idx_draw (draw_date)
) ENGINE=InnoDB DEFAULT CHARSET=big5 COLLATE=big5_chinese_ci;

CREATE TABLE IF NOT EXISTS lottery_draw_run (
  draw_date DATE NOT NULL,
  status ENUM('running','done') NOT NULL,
  started_at DATETIME DEFAULT NULL,
  finished_at DATETIME DEFAULT NULL,
  entrants INT NOT NULL DEFAULT 0,
  jackpots INT NOT NULL DEFAULT 0,
  announced TINYINT NOT NULL DEFAULT 0,
  PRIMARY KEY (draw_date)
) ENGINE=InnoDB DEFAULT CHARSET=big5 COLLATE=big5_chinese_ci;

CREATE TABLE IF NOT EXISTS lottery_god_item (
  source_id INT NOT NULL,
  rental_id INT NOT NULL,
  name_zh VARCHAR(64) NOT NULL,
  slot VARCHAR(32) NOT NULL,
  in_draw TINYINT NOT NULL DEFAULT 0,
  rent_sec INT NOT NULL DEFAULT 604800,
  PRIMARY KEY (source_id),
  UNIQUE KEY uk_rental (rental_id)
) ENGINE=InnoDB DEFAULT CHARSET=big5 COLLATE=big5_chinese_ci;

INSERT IGNORE INTO lottery_god_item (source_id, rental_id, name_zh, slot, in_draw, rent_sec) VALUES
(2630, 39631, '女神頸鍊(7日)', '飾品', 1, 604800),
(2629, 39632, '雷神腰帶(7日)', '飾品', 1, 604800),
(1530, 39633, '雷神之錘(7日)', '武器-單手錘', 0, 604800),
(2410, 39634, '史雷普尼爾之靴(7日)', '鞋子', 0, 604800),
(2541, 39635, '阿斯富力咖(7日)', '外袍', 0, 604800),
(2383, 39636, '布林喜德(7日)', '鎧甲', 0, 604800),
(2181, 39637, '海爾伯樂神盾(7日)', '盾', 0, 604800),
(2020, 39638, '耶夢加得法杖(7日)', '武器-雙手杖', 0, 604800),
(1161, 39639, '神器 三十二朔月(7日)', '武器-雙手劍', 0, 604800);

SHOW TABLES LIKE 'lottery_%';
SELECT source_id, rental_id, name_zh, slot, in_draw FROM lottery_god_item ORDER BY rental_id;
