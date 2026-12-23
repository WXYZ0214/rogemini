-- 清除「今天」的膜拜紀錄，讓受 bug 影響（顯示失敗但已寫入）或需重試的 IP 可再膜拜一次
-- 用法：把 @today 改成當日 YYYYMMDD，或直接用下方 DELETE（執行前可先 SELECT 確認）

-- SELECT ip, worship_ymd FROM rank_worship WHERE worship_ymd = 20260902;
-- DELETE FROM rank_worship WHERE worship_ymd = 20260902;
