-- 限時 VIP 卡：為 pandas_vip_level 新增終生等級與到期時間
-- 警告：開服與 Pandas 共用同一 MySQL（ragnarok）。執行後結構兩邊共用；
-- 正式服腳本／道具尚未同步前，請勿對正式玩家發放限時 VIP 卡。

ALTER TABLE `pandas_vip_level`
  ADD COLUMN `vip_base_level` TINYINT UNSIGNED NOT NULL DEFAULT 1
    COMMENT '終生／到期要回到的等級（最低1）' AFTER `vip_level`,
  ADD COLUMN `vip_expire` INT UNSIGNED NULL DEFAULT NULL
    COMMENT 'Unix 到期時間；NULL=無限時（純終生）' AFTER `vip_base_level`;

-- 既有列：終生等級同步目前等級（至少1），無到期
UPDATE `pandas_vip_level`
SET `vip_base_level` = GREATEST(`vip_level`, 1),
    `vip_expire` = NULL;
