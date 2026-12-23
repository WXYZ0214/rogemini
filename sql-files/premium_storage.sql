-- 2026-10-11 個人倉庫 Stor1～Stor3（conf/inter_server.yml ID 1～3，各 600 格，帳號共用）
-- 結構與 `storage` 完全相同；只建空表，不動既有資料
CREATE TABLE IF NOT EXISTS `stor1` LIKE `storage`;
CREATE TABLE IF NOT EXISTS `stor2` LIKE `storage`;
CREATE TABLE IF NOT EXISTS `stor3` LIKE `storage`;
