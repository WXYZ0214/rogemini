-- 正式服洗白：只留 login 1 (server_conn) + 2000000 (<REDACTED_ACCOUNT>) + char 150000 (測試)
-- 保留整張 cbt_reward_reg
-- 新帳號 AUTO_INCREMENT=2000001；新角色 AUTO_INCREMENT=2000000

SET NAMES utf8mb4;

-- ========== 角色相關（只留 150000） ==========
DELETE FROM inventory WHERE char_id <> 150000;
DELETE FROM cart_inventory WHERE char_id <> 150000;
DELETE FROM skill WHERE char_id <> 150000;
DELETE FROM memo WHERE char_id <> 150000;
DELETE FROM hotkey WHERE char_id <> 150000;
DELETE FROM quest WHERE char_id <> 150000;
DELETE FROM achievement WHERE char_id <> 150000;
DELETE FROM char_reg_num WHERE char_id <> 150000;
DELETE FROM char_reg_str WHERE char_id <> 150000;
DELETE FROM char_title WHERE char_id <> 150000;
DELETE FROM sc_data WHERE char_id <> 150000;
DELETE FROM bonus_script WHERE char_id <> 150000;
DELETE FROM skillcooldown WHERE char_id <> 150000;
DELETE FROM friends WHERE char_id <> 150000 OR friend_id <> 150000;
DELETE FROM elemental WHERE char_id <> 150000;
TRUNCATE TABLE skill_homunculus;
DELETE FROM homunculus WHERE char_id <> 150000;
DELETE FROM mercenary WHERE char_id <> 150000;
DELETE FROM mercenary_owner WHERE char_id <> 150000;
DELETE FROM pet WHERE char_id <> 150000;
DELETE FROM autoloot_config WHERE char_id <> 150000;
DELETE FROM autoloot_items WHERE char_id <> 150000;
DELETE FROM char_configs WHERE char_id <> 150000;
DELETE FROM merchant_configs WHERE char_id <> 150000;
DELETE FROM party_bookings WHERE char_id <> 150000;
DELETE FROM suspend WHERE char_id <> 150000;
DELETE FROM buyingstores WHERE char_id <> 150000;
DELETE FROM vendings WHERE char_id <> 150000;
TRUNCATE TABLE buyingstore_items;
TRUNCATE TABLE vending_items;

DELETE FROM mail_attachments;
DELETE FROM mail WHERE send_id <> 150000 AND dest_id <> 150000;
TRUNCATE TABLE auction;

-- ========== 公會／隊伍 ==========
DELETE FROM guild_member WHERE char_id <> 150000;
DELETE FROM guild_alliance WHERE guild_id <> 3 AND alliance_id <> 3;
TRUNCATE TABLE guild_castle;
DELETE FROM guild_emblems WHERE guild_id <> 3;
DELETE FROM guild_expulsion WHERE guild_id <> 3;
DELETE FROM guild_position WHERE guild_id <> 3;
DELETE FROM guild_skill WHERE guild_id <> 3;
DELETE FROM guild_storage WHERE guild_id <> 3;
TRUNCATE TABLE guild_storage_log;
DELETE FROM guild WHERE guild_id <> 3;
TRUNCATE TABLE party;

UPDATE ``char`` SET party_id = 0, partner_id = 0, father = 0, mother = 0, child = 0 WHERE char_id = 150000;

-- ========== 帳號相關（只留 1、2000000） ==========
DELETE FROM acc_reg_num WHERE account_id NOT IN (1, 2000000);
DELETE FROM acc_reg_str WHERE account_id NOT IN (1, 2000000);
DELETE FROM global_acc_reg_num WHERE account_id NOT IN (1, 2000000);
DELETE FROM global_acc_reg_str WHERE account_id NOT IN (1, 2000000);
DELETE FROM storage WHERE account_id NOT IN (1, 2000000);
DELETE FROM pandas_vip_level WHERE account_id NOT IN (1, 2000000);
DELETE FROM pandas_vip_exp WHERE account_id NOT IN (1, 2000000);
DELETE FROM user_configs WHERE account_id NOT IN (1, 2000000);
DELETE FROM char_configs WHERE account_id NOT IN (1, 2000000);
DELETE FROM merchant_configs WHERE account_id NOT IN (1, 2000000);
DELETE FROM suspend WHERE account_id NOT IN (1, 2000000);
DELETE FROM sc_data WHERE account_id NOT IN (0, 1, 2000000);
DELETE FROM skillcooldown WHERE account_id NOT IN (0, 1, 2000000);
DELETE FROM party_bookings WHERE account_id NOT IN (1, 2000000);
DELETE FROM buyingstores WHERE account_id NOT IN (1, 2000000);
DELETE FROM vendings WHERE account_id NOT IN (1, 2000000);
DELETE FROM pet WHERE account_id NOT IN (1, 2000000);

-- ========== 日誌 ==========
TRUNCATE TABLE loginlog;
TRUNCATE TABLE charlog;
TRUNCATE TABLE atcommandlog;
TRUNCATE TABLE picklog;
TRUNCATE TABLE zenylog;
TRUNCATE TABLE npclog;
TRUNCATE TABLE chatlog;
TRUNCATE TABLE mvplog;
TRUNCATE TABLE cashlog;
TRUNCATE TABLE branchlog;
TRUNCATE TABLE feedinglog;
TRUNCATE TABLE interlog;
TRUNCATE TABLE gm_tool_log;
TRUNCATE TABLE rank_worship;
TRUNCATE TABLE ipbanlist;

-- ========== 主表 ==========
DELETE FROM ``char`` WHERE char_id <> 150000;
DELETE FROM login WHERE account_id NOT IN (1, 2000000);

ALTER TABLE login AUTO_INCREMENT = 2000001;
ALTER TABLE ``char`` AUTO_INCREMENT = 2000000;
