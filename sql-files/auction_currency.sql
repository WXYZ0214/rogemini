-- =============================================================
-- 寄賣商品：auction 表新增 currency 欄位（0=Zeny 1=P點）
-- 用途：拍賣行雙幣別（見 寄賣商品_企劃.md）
--
-- 執行順序：**先於** char-server／map-server 新 binary 上線執行
-- （新 char 有容錯：缺欄位會警告並退回舊查詢，但新標的幣別無法記錄）
-- 重跑安全：已存在欄位時 ALTER 會報錯，先查再跑即可
-- =============================================================

-- 檢查（選跑）：有結果＝已加過欄位
SELECT COLUMN_NAME FROM information_schema.COLUMNS
WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'auction' AND COLUMN_NAME = 'currency';

-- 正式加欄位（只跑一次）
ALTER TABLE `auction` ADD COLUMN `currency` tinyint(1) NOT NULL DEFAULT 0;
