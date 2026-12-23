-- 膜拜改為依「IP + NPC」每日各一次（波妞／雨天互不佔額）
-- 執行：mysql … ragnarok < rank_worship_multi_npc.sql

ALTER TABLE `rank_worship`
  ADD COLUMN `npc` VARCHAR(32) NOT NULL DEFAULT 'ponyo' COMMENT '膜拜對象鍵：ponyo／rain 等' AFTER `ip`;

ALTER TABLE `rank_worship` DROP PRIMARY KEY;
ALTER TABLE `rank_worship` ADD PRIMARY KEY (`ip`, `npc`);
