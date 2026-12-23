$enc=[Text.Encoding]::GetEncoding(950); $ts=Get-Date -f yyyyMMdd_HHmmss
$cfg = @'
	// 傷害排行：累積對攻城怪（雜兵／百人長／親衛／裂界皇）傷害；第 1 名 天賦 +5＋箱 x5；累積 > 10000 另得箱 x1
	.dmg_top_tp = 5;
	.dmg_top_box = 5;
	.dmg_bonus_min = 10000;
	.dmg_bonus_box = 1;
	// 同 IP（login.last_ip）最多 .ip_max 個帳號領獎，超過的隨機排除；127.0.0.1／空白視為未知不限制
	.ip_max = 3;
'@
$ev = @'
// 累積傷害（寵物／生命體／傭兵算主人）
OnPCAttackExpress:
	if (!.running || @attack_target_type != BL_MOB || strcharinfo(3) != .map$)
		end;
	.@m = @attack_target_mobid;
	if (.@m != 31047 && inarray(.elite_pool, .@m) < 0 && inarray(.normal_pool, .@m) < 0)
		end;
	.@d = @attack_damage_right + @attack_damage_left;
	if (.@d <= 0)
		end;
	.@aid = getcharid(3);
	.@k = inarray(.d_aid, .@aid);
	if (.@k < 0)
		.@k = getarraysize(.d_aid);
	.d_aid[.@k] = .@aid;
	.d_cid[.@k] = getcharid(0);
	.d_val[.@k] = min(.d_val[.@k] + .@d, 2000000000);
	end;

'@
$subs = @'
// 同 IP 限制：參戰＋傷害名單合併、隨機排序，每個已知 IP 最多 .ip_max 個帳號，其餘從兩份名單移除（不發任何獎勵）
L_IPFilter:
	.ip_banned = 0;
	.@n = 0;
	for (.@i = 0; .@i < getarraysize(.p_aid); .@i++)
		.@all[.@n++] = .p_aid[.@i];
	for (.@i = 0; .@i < getarraysize(.d_aid); .@i++)
		if (inarray(.@all, .d_aid[.@i]) < 0)
			.@all[.@n++] = .d_aid[.@i];
	if (!.@n)
		return;
	.@fl = freeloop();
	freeloop(1);
	for (.@i = .@n - 1; .@i > 0; .@i--) {
		.@j = rand(.@i + 1);
		.@t = .@all[.@i]; .@all[.@i] = .@all[.@j]; .@all[.@j] = .@t;
	}
	for (.@i = 0; .@i < .@n; .@i++) {
		deletearray .@ipr$;
		query_sql("SELECT `last_ip` FROM `login` WHERE `account_id`=" + .@all[.@i] + " LIMIT 1", .@ipr$);
		.@ip$ = .@ipr$[0];
		if (.@ip$ == "" || .@ip$ == "127.0.0.1" || .@ip$ == "::1" || .@ip$ == "::ffff:127.0.0.1" || .@ip$ == "0.0.0.0")
			continue;
		.@k = inarray(.@ips$, .@ip$);
		if (.@k < 0) {
			.@k = getarraysize(.@ips$);
			.@ips$[.@k] = .@ip$;
		}
		if (.@ipc[.@k] >= .ip_max)
			.@ban[getarraysize(.@ban)] = .@all[.@i];
		else
			.@ipc[.@k]++;
	}
	.ip_banned = getarraysize(.@ban);
	if (.ip_banned) {
		.@c = 0;
		for (.@i = 0; .@i < getarraysize(.p_aid); .@i++)
			if (inarray(.@ban, .p_aid[.@i]) < 0) {
				.@na[.@c] = .p_aid[.@i]; .@nc[.@c] = .p_cid[.@i]; .@c++;
			}
		deletearray .p_aid; deletearray .p_cid;
		if (.@c) { copyarray .p_aid[0], .@na[0], .@c; copyarray .p_cid[0], .@nc[0], .@c; }
		.@c = 0;
		for (.@i = 0; .@i < getarraysize(.d_aid); .@i++)
			if (inarray(.@ban, .d_aid[.@i]) < 0) {
				.@da[.@c] = .d_aid[.@i]; .@dc[.@c] = .d_cid[.@i]; .@dv[.@c] = .d_val[.@i]; .@c++;
			}
		deletearray .d_aid; deletearray .d_cid; deletearray .d_val;
		if (.@c) { copyarray .d_aid[0], .@da[0], .@c; copyarray .d_cid[0], .@dc[0], .@c; copyarray .d_val[0], .@dv[0], .@c; }
		announce "【攻城掠地】同 IP 超過 " + .ip_max + " 個帳號，已隨機排除 " + .ip_banned + " 個帳號的獎勵。", bc_all, "0xFF9966";
	}
	freeloop(.@fl);
	return;

// 傷害獎勵（勝敗都發）：第 1 名 天賦 +.dmg_top_tp＋箱 x.dmg_top_box；累積 > .dmg_bonus_min 另得箱 x.dmg_bonus_box；箱一律寄郵件
L_DmgReward:
	.@n = getarraysize(.d_aid);
	if (!.@n)
		return;
	.@top = 0;
	for (.@i = 1; .@i < .@n; .@i++)
		if (.d_val[.@i] > .d_val[.@top])
			.@top = .@i;
	.@orig = playerattached();
	.@fl = freeloop();
	freeloop(1);
	.@bonus_n = 0;
	for (.@i = 0; .@i < .@n; .@i++) {
		.@b = 0;
		.@tp = 0;
		if (.@i == .@top) {
			.@b += .dmg_top_box;
			.@tp += .dmg_top_tp;
		}
		if (.d_val[.@i] > .dmg_bonus_min) {
			.@b += .dmg_bonus_box;
			.@bonus_n++;
		}
		if (.@b <= 0 && .@tp <= 0)
			continue;
		if (.@tp > 0)
			query_sql("INSERT INTO `talent_points` (`char_id`,`sp`,`spent`) VALUES (" + .d_cid[.@i] + "," + .@tp + ",0) ON DUPLICATE KEY UPDATE `sp`=`sp`+" + .@tp);
		if (.@b > 0) {
			deletearray .@mi; deletearray .@ma;
			setarray .@mi[0], 39254;
			setarray .@ma[0], .@b;
			mail .d_cid[.@i], "攻城掠地", "攻城掠地傷害獎勵", "累積傷害 " + .d_val[.@i] + ((.@i == .@top) ? "（第 1 名）" : "") + "。附件：攻城掠地箱 x" + .@b + "。", 0, .@mi, .@ma;
		}
		if (attachrid(.d_aid[.@i])) {
			if (getcharid(0) == .d_cid[.@i]) {
				if (.@tp > 0)
					callfunc "F_TalentLoad";
				dispbottom "【攻城掠地】傷害獎勵：累積傷害 " + .d_val[.@i] + "，攻城掠地箱 x" + .@b + "（已寄郵件）" + (.@tp > 0 ? "、天賦點數 +" + .@tp : "") + "。", 0x66FF66;
			}
		}
	}
	freeloop(.@fl);
	detachrid;
	if (.@orig)
		attachrid .@orig;
	deletearray .@tn$;
	query_sql("SELECT `name` FROM `char` WHERE `char_id`=" + .d_cid[.@top], .@tn$);
	announce "【攻城掠地】傷害第 1 名：" + .@tn$[0] + "（" + .d_val[.@top] + "）獲得天賦點數 +" + .dmg_top_tp + "＋攻城掠地箱 x" + .dmg_top_box + "；累積傷害超過 " + .dmg_bonus_min + " 的 " + .@bonus_n + " 人各得攻城掠地箱 x" + .dmg_bonus_box + "！", bc_all, "0xFFCC00";
	deletearray .d_aid; deletearray .d_cid; deletearray .d_val;
	return;

'@
function Fix($s){ return ($s -replace "`r","") -replace "`n","`r`n" }
function Rep($a,$b){ if($script:t.Contains($a)){ $i=$script:t.IndexOf($a); $script:t=$script:t.Substring(0,$i)+$b+$script:t.Substring($i+$a.Length); $script:n++ } else { "MISS: $($a.Substring(0,[Math]::Min(30,$a.Length)))" } }
foreach($root in 'C:\Users\adi\Desktop\開服','C:\Users\adi\Desktop\Pandas-1.2.4'){
 $f="$root\npc\custom\攻城掠地.txt"; Copy-Item $f "$f.bak_dmgrank_$ts"; $script:t=[IO.File]::ReadAllText($f,$enc); $script:n=0
 Rep "`t.talent_lose = 1;`r`n" ("`t.talent_lose = 1;`r`n"+(Fix $cfg))
 Rep "`t.kills = 0;`r`n`tdeletearray .p_aid;" "`t.kills = 0;`r`n`tdeletearray .d_aid; deletearray .d_cid; deletearray .d_val;`r`n`tdeletearray .p_aid;"
 Rep "`tcallsub L_Reward, .@result;" "`tcallsub L_IPFilter;`r`n`tcallsub L_Reward, .@result;`r`n`tcallsub L_DmgReward;"
 Rep "OnPCLoginEvent:" ((Fix $ev)+"OnPCLoginEvent:")
 Rep "// ---------- 全服效果 ----------" ((Fix $subs)+"// ---------- 全服效果 ----------")
 Rep "敗 箱 x1＋副本積分 10＋天賦點數 1" "敗 箱 x1＋副本積分 10＋天賦點數 1`r`n//= 傷害排行（勝敗皆發）：第 1 名 天賦 +5＋箱 x5；累積 > 10000 箱 x1；同 IP 最多 3 帳號（隨機）領獎"
 "$root repl=$script:n roundtrip=" + ($enc.GetString($enc.GetBytes($script:t)) -eq $script:t)
 [IO.File]::WriteAllText($f,$script:t,$enc) }
fc.exe /b 'C:\Users\adi\Desktop\開服\npc\custom\攻城掠地.txt' 'C:\Users\adi\Desktop\Pandas-1.2.4\npc\custom\攻城掠地.txt' | select -last 1
