-- 修復：default_codepage=big5 時寫入 latin1 會把中文轉成 '?' (0x3F)
-- 改 VARBINARY 不做字元集轉換，原樣保存客戶端 Big5 位元組
ALTER TABLE `auto_announce` MODIFY `msg` VARBINARY(200) NOT NULL DEFAULT '';
-- 舊列已是 '?' 無法還原，清空後請 GM 重加
DELETE FROM `auto_announce`;
