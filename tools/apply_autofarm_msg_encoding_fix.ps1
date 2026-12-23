# 自動練功訊息編碼修復：UTF-8 硬編碼 → msg_txt_cn + Big5 map_msg_conf
# 若檔案被 Cursor 鎖定，請先關閉 pc.cpp / pc.hpp / script.cpp 分頁後再執行
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

function Apply-TextReplace($path, $old, $new) {
    $full = Join-Path $root $path
    $c = [System.IO.File]::ReadAllText($full)
    if ($c -notlike "*$old*") {
        if ($c -like "*$new*") { Write-Host "SKIP (already applied): $path" ; return }
        throw "Pattern not found in $path"
    }
    $c = $c.Replace($old, $new)
    $tmp = $full + '.tmp_apply'
    [System.IO.File]::WriteAllText($tmp, $c, [System.Text.UTF8Encoding]::new($false))
    Move-Item -LiteralPath $tmp -Destination $full -Force
    Write-Host "OK: $path"
}

# pc.hpp
Apply-TextReplace 'src\map\pc.hpp' @'
#ifdef Pandas_AutoFarming_System
bool pc_autofarm_start(map_session_data *sd);
void pc_autofarm_stop(map_session_data *sd, const char *reason = nullptr);
'@ @'
#ifdef Pandas_AutoFarming_System
// msg_txt_cn 編號（conf 3150+），勿在程式內硬編 UTF-8 中文送 clif_displaymessage
enum e_autofarm_msg : int {
	AF_MSG_STOP_WITH_REASON = 150,
	AF_MSG_STOP = 151,
	AF_MSG_REASON_USE_ITEM = 152,
	AF_MSG_REASON_LOGOUT = 153,
	AF_MSG_REASON_QUOTA = 154,
	AF_MSG_REASON_MAP_CHANGE = 155,
	AF_MSG_REASON_VIP_EXPIRED = 156,
	AF_MSG_REASON_MAP_FORBIDDEN = 157,
	AF_MSG_REASON_ADMIN_STOP = 158,
	AF_MSG_REASON_SCRIPT = 159,
	AF_MSG_REASON_GM_JUMPTO = 160,
	AF_MSG_REASON_USE_SKILL = 161,
	AF_MSG_REASON_SERVER_SHUTDOWN = 162,
	AF_MSG_QUOTA_EMPTY = 163,
	AF_MSG_STARTED = 164,
	AF_MSG_NOTIFY_UNLIMITED = 165,
	AF_MSG_NOTIFY_REMAIN = 166,
	AF_MSG_TELEPORT_ZENY_FAIL = 167,
	AF_MSG_HP_ITEM_EMPTY = 168,
	AF_MSG_SP_ITEM_EMPTY = 169,
	AF_MSG_AUTOARROW_WEIGHT = 170,
	AF_MSG_AUTOARROW_SPACE = 171,
	AF_MSG_AUTOARROW_ZENY = 172,
	AF_MSG_ADMIN_STOP_ALL = 173,
	AF_MSG_AUTOASSIST_START = 174,
	AF_MSG_AUTOASSIST_STOP = 175,
};
bool pc_autofarm_start(map_session_data *sd);
void pc_autofarm_stop(map_session_data *sd, int reason_msg = -1);
'@

# pc.cpp - simple replacements
$pcCpp = Join-Path $root 'src\map\pc.cpp'
$c = [System.IO.File]::ReadAllText($pcCpp)
$simple = @{
    'pc_autofarm_stop(sd, "玩家使用道具")' = 'pc_autofarm_stop(sd, AF_MSG_REASON_USE_ITEM)'
    'pc_autofarm_stop(sd, "角色登出/斷線")' = 'pc_autofarm_stop(sd, AF_MSG_REASON_LOGOUT)'
    'pc_autofarm_stop(sd, "掛機時數已用完")' = 'pc_autofarm_stop(sd, AF_MSG_REASON_QUOTA)'
    'pc_autofarm_stop(sd, "地圖變更（可能觸發傳送點）")' = 'pc_autofarm_stop(sd, AF_MSG_REASON_MAP_CHANGE)'
    'pc_autofarm_stop(sd, "VIP 已到期")' = 'pc_autofarm_stop(sd, AF_MSG_REASON_VIP_EXPIRED)'
    'pc_autofarm_stop(sd, "此地圖禁止自動練功")' = 'pc_autofarm_stop(sd, AF_MSG_REASON_MAP_FORBIDDEN)'
    'pc_autofarm_stop(sd, "管理員緊急停止")' = 'pc_autofarm_stop(sd, AF_MSG_REASON_ADMIN_STOP)'
    'clif_displaymessage(sd->fd, "自動練功時數已用完")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_QUOTA_EMPTY))'
    'pc_autofarm_notify_remain(sd, "自動練功已啟動")' = 'pc_autofarm_notify_remain(sd, AF_MSG_STARTED)'
    'clif_displaymessage(sd->fd, "自動傳送失敗：Zeny 不足。")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_TELEPORT_ZENY_FAIL))'
    'clif_displaymessage(sd->fd, "補血物品已用完")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_HP_ITEM_EMPTY))'
    'clif_displaymessage(sd->fd, "補魔物品已用完")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_SP_ITEM_EMPTY))'
    'clif_displaymessage(sd->fd, "自動補箭失敗：負重已滿，請減輕負重。")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_AUTOARROW_WEIGHT))'
    'clif_displaymessage(sd->fd, "自動補箭失敗：背包空間或負重不足。")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_AUTOARROW_SPACE))'
    'clif_displaymessage(sd->fd, "自動補箭失敗：Zeny 不足。")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_AUTOARROW_ZENY))'
    'clif_displaymessage(sd->fd, "管理員已緊急停止所有自動練功")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_ADMIN_STOP_ALL))'
    'clif_displaymessage(sd->fd, "自動輔助已啟動 (補品/輔助技能)")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_AUTOASSIST_START))'
    'clif_displaymessage(sd->fd, "自動輔助已停止")' = 'clif_displaymessage(sd->fd, msg_txt_cn(sd, AF_MSG_AUTOASSIST_STOP))'
}
foreach ($k in $simple.Keys) { $c = $c.Replace($k, $simple[$k]) }

Apply-TextReplace 'src\map\pc.cpp' @'
static void pc_autofarm_notify_remain(map_session_data *sd, const char *prefix)
{
	char buf[128];
	int remain = pc_autofarm_remain_sec_calc(sd);
	if (remain < 0)
		snprintf(buf, sizeof(buf), "%s（今日時數不限制）", prefix);
	else
		snprintf(buf, sizeof(buf), "%s（剩餘 %d 小時 %d 分）", prefix, remain / 3600, (remain % 3600) / 60);
	clif_displaymessage(sd->fd, buf);
}
'@ @'
static void pc_autofarm_notify_remain(map_session_data *sd, int prefix_msg)
{
	char buf[128];
	int remain = pc_autofarm_remain_sec_calc(sd);
	if (remain < 0)
		snprintf(buf, sizeof(buf), msg_txt_cn(sd, AF_MSG_NOTIFY_UNLIMITED), msg_txt_cn(sd, prefix_msg));
	else
		snprintf(buf, sizeof(buf), msg_txt_cn(sd, AF_MSG_NOTIFY_REMAIN), msg_txt_cn(sd, prefix_msg), remain / 3600, (remain % 3600) / 60);
	clif_displaymessage(sd->fd, buf);
}
'@

Apply-TextReplace 'src\map\pc.cpp' @'
void pc_autofarm_stop(map_session_data *sd, const char *reason) {
'@ @'
void pc_autofarm_stop(map_session_data *sd, int reason_msg) {
'@

Apply-TextReplace 'src\map\pc.cpp' @'
	// 顯示停止原因
	char stop_msg[256];
	if (reason && reason[0])
		snprintf(stop_msg, sizeof(stop_msg), "自動練功已停止（原因：%s）", reason);
	else
		snprintf(stop_msg, sizeof(stop_msg), "自動練功已停止");
	clif_displaymessage(sd->fd, stop_msg);

	// 記錄到伺服器日誌方便排查
	ShowInfo("[Autofarm] %s (AID:%d CID:%d) stopped: %s\n",
		sd->status.name, sd->status.account_id, sd->status.char_id,
		reason ? reason : "unknown");
'@ @'
	// 顯示停止原因
	char stop_msg[256];
	if (reason_msg >= 0)
		snprintf(stop_msg, sizeof(stop_msg), msg_txt_cn(sd, AF_MSG_STOP_WITH_REASON), msg_txt_cn(sd, reason_msg));
	else
		safestrncpy(stop_msg, msg_txt_cn(sd, AF_MSG_STOP), sizeof(stop_msg));
	clif_displaymessage(sd->fd, stop_msg);

	// 記錄到伺服器日誌方便排查
	ShowInfo("[Autofarm] %s (AID:%d CID:%d) stopped: reason_msg=%d\n",
		sd->status.name, sd->status.account_id, sd->status.char_id,
		reason_msg);
'@

# script.cpp
Apply-TextReplace 'src\map\script.cpp' 'pc_autofarm_stop(sd, "腳本命令停止")' 'pc_autofarm_stop(sd, AF_MSG_REASON_SCRIPT)'

Write-Host 'Done. Rebuild map-server and @reloadscript not needed for C++ changes.'
