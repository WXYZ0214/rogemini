-- VIP rework migration (review/edit before execution; intentionally not executed).
-- Below-VIP base rows with no live term (or an expired term) become ordinary benefits.
UPDATE `pandas_vip_level`
SET `vip_level` = 3, `vip_base_level` = 3, `vip_expire` = NULL
WHERE `vip_base_level` < 4
  AND (`vip_expire` IS NULL OR `vip_expire` <= UNIX_TIMESTAMP());

-- Keep a live limited term active: normalize only its base; preserve vip_level and vip_expire.
UPDATE `pandas_vip_level`
SET `vip_base_level` = 3
WHERE `vip_base_level` < 4
  AND `vip_expire` > UNIX_TIMESTAMP();

-- Any legacy base VIP4/5 becomes the single permanent VIP5, regardless of
-- whether a temporary VIP is currently active; expiration is intentionally cleared.
UPDATE `pandas_vip_level`
SET `vip_level` = 5, `vip_base_level` = 5, `vip_expire` = NULL
WHERE `vip_base_level` >= 4;
