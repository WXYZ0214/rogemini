-- ============================================================
-- 引薦禮：段譽、捨命奪君子 兩組下線「只解約、不收回獎勵」
-- 2026-11-16 準備；老闆說上正式服時才在正式服執行
-- 前置：先跑 referral_v2.sql（需要 unbind_reason 欄位）
-- 效果：valid=0 → 不再發達標獎、不再有儲值回饋；已發的道具與 P 點不動
-- ============================================================

-- 1) 備份（執行前）
CREATE TABLE IF NOT EXISTS `referral_bind_bak_20261116_ring` AS
  SELECT * FROM `referral_bind` WHERE `referrer_aid` IN (2000372, 2000316);

-- 2) 預覽（應為 21 筆 valid=1）
SELECT `referrer_aid`, `invitee_aid`, `valid`, `bound_at` FROM `referral_bind`
WHERE `valid` = 1 AND (
  (`referrer_aid` = 2000372 AND `invitee_aid` IN (2000334,2000325,2000445,2000364,2000365,2000505,2000436,2000440,2000382,2000423,2000426,2000340,2000345,2000346,2000347,2000350,2000352))
  OR
  (`referrer_aid` = 2000316 AND `invitee_aid` IN (2000658,2000454,2000453,2000390))
) LIMIT 50;

-- 3) 解約
UPDATE `referral_bind` SET `valid` = 0, `unbind_reason` = 'gm_ring_20261116'
WHERE `valid` = 1 AND (
  (`referrer_aid` = 2000372 AND `invitee_aid` IN (2000334,2000325,2000445,2000364,2000365,2000505,2000436,2000440,2000382,2000423,2000426,2000340,2000345,2000346,2000347,2000350,2000352))
  OR
  (`referrer_aid` = 2000316 AND `invitee_aid` IN (2000658,2000454,2000453,2000390))
);

-- 4) 新制未領獎勵一併作廢（舊綁定通常沒有，保險用）
UPDATE `referral_reward` SET `void` = 1, `claimed_at` = NOW()
WHERE `kind` = 1 AND `claimed_at` IS NULL AND `invitee_aid` IN
 (2000334,2000325,2000445,2000364,2000365,2000505,2000436,2000440,2000382,2000423,2000426,2000340,2000345,2000346,2000347,2000350,2000352,2000658,2000454,2000453,2000390);

-- 5) 驗證（應為 21）
SELECT COUNT(*) AS unbound FROM `referral_bind` WHERE `unbind_reason` = 'gm_ring_20261116';
