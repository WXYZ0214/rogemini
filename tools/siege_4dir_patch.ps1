$enc=[Text.Encoding]::GetEncoding(950); $ts=Get-Date -f yyyyMMdd_HHmmss
function Fix($s){ return ($s -replace "`r","") -replace "`n","`r`n" }
function Rep($a,$b){ $a=Fix $a; $b=Fix $b; $c=([regex]::Matches($script:t,[regex]::Escape($a))).Count; if($c -ge 1){ $i=$script:t.IndexOf($a); $script:t=$script:t.Substring(0,$i)+$b+$script:t.Substring($i+$a.Length); $script:n++; if($c -gt 1){"MULTI($c): $($a.Substring(0,40))"} } else { "MISS: $($a.Substring(0,[Math]::Min(50,$a.Length)))" } }
$arrays = Get-Content "$PSScriptRoot\siege_arrays.txt" -Raw -Encoding UTF8
$subs = @'
// ---------- 四方出兵／巡邏 ----------
// 方向 0 南門、1 北、2 西、3 東；.wpx/.wpy 每方向 12 格（地圖 BFS 預算路線，最後一點國王前 127,162）
// getarg：GID, x, y；不在登記表或偏離目前路點超過 14 格 → 重新找最近路點
L_MobRoute:
	.@gid = getarg(0);
	.@x = getarg(1);
	.@y = getarg(2);
	.@k = inarray(.mr_gid, .@gid);
	.@far = 1;
	if (.@k >= 0) {
		.@b = .mr_dir[.@k] * 12 + .mr_wp[.@k];
		.@ax = .wpx[.@b] - .@x;
		.@ay = .wpy[.@b] - .@y;
		if (.@ax < 0) .@ax = -.@ax;
		if (.@ay < 0) .@ay = -.@ay;
		.@far = ((.@ax > .@ay ? .@ax : .@ay) > 14);
	}
	if (.@far) {
		.@bd = 9999;
		for (.@d = 0; .@d < 4; .@d++)
			for (.@i = 0; .@i < .wpn[.@d]; .@i++) {
				.@ax = .wpx[.@d * 12 + .@i] - .@x;
				.@ay = .wpy[.@d * 12 + .@i] - .@y;
				if (.@ax < 0) .@ax = -.@ax;
				if (.@ay < 0) .@ay = -.@ay;
				.@v = (.@ax > .@ay) ? .@ax : .@ay;
				if (.@v < .@bd) {
					.@bd = .@v;
					.@bdir = .@d;
					.@bi = .@i;
				}
			}
		if (.@k < 0)
			.@k = getarraysize(.mr_gid);
		.mr_gid[.@k] = .@gid;
		.mr_dir[.@k] = .@bdir;
		.mr_wp[.@k] = .@bi;
	}
	.@last = .wpn[.mr_dir[.@k]] - 1;
	.@b = .mr_dir[.@k] * 12 + .mr_wp[.@k];
	.@ax = .wpx[.@b] - .@x;
	.@ay = .wpy[.@b] - .@y;
	if (.@ax < 0) .@ax = -.@ax;
	if (.@ay < 0) .@ay = -.@ay;
	if ((.@ax > .@ay ? .@ax : .@ay) <= 2 && .mr_wp[.@k] < .@last) {
		.mr_wp[.@k]++;
		.@b++;
	}
	callsub L_MoveToward, .@gid, .@x, .@y, .wpx[.@b], .wpy[.@b], (.mr_wp[.@k] >= .@last) ? 2 : 0;
	return;

// 冒險者／神官閒置：離國王超過 .patrol_leash 格就沿路點回來；否則 .patrol_rate% 機率走向國王周圍隨機巡邏點（預算可達點，半徑約 16）
L_Patrol:
	.@ax = getarg(1) - .king_x;
	.@ay = getarg(2) - .king_y;
	if (.@ax < 0) .@ax = -.@ax;
	if (.@ay < 0) .@ay = -.@ay;
	if ((.@ax > .@ay ? .@ax : .@ay) > .patrol_leash) {
		callsub L_MobRoute, getarg(0), getarg(1), getarg(2);
		return;
	}
	if (rand(100) < .patrol_rate) {
		.@p = rand(getarraysize(.ptx));
		callsub L_MoveToward, getarg(0), getarg(1), getarg(2), .ptx[.@p], .pty[.@p], 1;
	}
	return;

// 禁軍閒置：離國王超過 6 格回防；否則偶爾在國王 5 格內走動
L_GuardPatrol:
	.@ax = getarg(1) - .king_x;
	.@ay = getarg(2) - .king_y;
	if (.@ax < 0) .@ax = -.@ax;
	if (.@ay < 0) .@ay = -.@ay;
	if ((.@ax > .@ay ? .@ax : .@ay) > 6) {
		callsub L_Route, getarg(0), getarg(1), getarg(2), .king_x, .king_y, 5;
		return;
	}
	if (rand(100) < .patrol_rate) {
		callsub L_FindCell, .king_x, .king_y, 5;
		callsub L_MoveToward, getarg(0), getarg(1), getarg(2), .fx, .fy, 0;
	}
	return;

'@
foreach($root in 'C:\Users\adi\Desktop\開服','C:\Users\adi\Desktop\Pandas-1.2.4'){
 $f="$root\npc\custom\攻城掠地.txt"; Copy-Item $f "$f.bak_4dir_$ts"; $script:t=[IO.File]::ReadAllText($f,$enc); $script:n=0
 Rep "	.spawn_y = 110;`n" ("	.spawn_y = 110;`n	// 四方出兵（0 南門／1 北／2 西／3 東）＋路點；冒險者／神官巡邏點（國王周圍約 16 格內）`n" + $arrays + "	.patrol_rate = 30;`n	.patrol_leash = 18;`n")
 Rep "	.kills = 0;`n	deletearray .d_aid;" "	.kills = 0;`n	deletearray .mr_gid; deletearray .mr_dir; deletearray .mr_wp;`n	deletearray .d_aid;"
 Rep @'
		.@x = rand(.spawn_x1, .spawn_x2);
		if (.@i < .@elite)
			monster .map$, .@x, .spawn_y, "裂界百人長", .elite_pool[rand(getarraysize(.elite_pool))], 1, strnpcinfo(3) + "::OnSiegeMobDead";
		else
			monster .map$, .@x, .spawn_y, "裂界雜兵", .normal_pool[rand(getarraysize(.normal_pool))], 1, strnpcinfo(3) + "::OnSiegeMobDead";
		.@gid = $@mobid[0];
		.mob_gid[getarraysize(.mob_gid)] = .@gid;
		.alive++;
		callsub L_Route, .@gid, .@x, .spawn_y, .king_x, .king_y - 2, 2;
	}
	mapannounce .map$, "【攻城掠地】第 " + .wave + "/" + .wave_total + " 波裂界大軍來襲！（百人長 " + .@elite + " 隻）", bc_map, "0xFFCC00";
'@ @'
		// 每隻隨機挑方向（四方人數隨機分配）
		.@dir = rand(4);
		.@cnt[.@dir]++;
		callsub L_FindCell, .sp_x[.@dir], .sp_y[.@dir], 3;
		.@x = .fx;
		.@y = .fy;
		if (.@i < .@elite)
			monster .map$, .@x, .@y, "裂界百人長", .elite_pool[rand(getarraysize(.elite_pool))], 1, strnpcinfo(3) + "::OnSiegeMobDead";
		else
			monster .map$, .@x, .@y, "裂界雜兵", .normal_pool[rand(getarraysize(.normal_pool))], 1, strnpcinfo(3) + "::OnSiegeMobDead";
		.@gid = $@mobid[0];
		.mob_gid[getarraysize(.mob_gid)] = .@gid;
		.alive++;
		.@k = getarraysize(.mr_gid);
		.mr_gid[.@k] = .@gid;
		.mr_dir[.@k] = .@dir;
		.mr_wp[.@k] = 0;
		callsub L_MobRoute, .@gid, .@x, .@y;
	}
	mapannounce .map$, "【攻城掠地】第 " + .wave + "/" + .wave_total + " 波裂界大軍來襲！南 " + .@cnt[0] + "／北 " + .@cnt[1] + "／西 " + .@cnt[2] + "／東 " + .@cnt[3] + "（百人長 " + .@elite + " 隻）", bc_map, "0xFFCC00";
'@
 Rep @'
		.@x = rand(.spawn_x1, .spawn_x2);
		monster .map$, .@x, .spawn_y, "裂界皇"
'@ @'
		.@dir = rand(4);
		callsub L_FindCell, .sp_x[.@dir], .sp_y[.@dir], 3;
		monster .map$, .fx, .fy, "裂界皇"
'@
 Rep "		if (!.@d[UMOB_TARGETID])`n			callsub L_Route, .mob_gid[.@i], .@d[UMOB_X], .@d[UMOB_Y], .king_x, .king_y - 2, 2;" "		if (!.@d[UMOB_TARGETID])`n			callsub L_MobRoute, .mob_gid[.@i], .@d[UMOB_X], .@d[UMOB_Y];"
 Rep "		if (!unitexists(.mob_gid[.@i], 1)) {`n			deletearray .mob_gid[.@i], 1;" "		if (!unitexists(.mob_gid[.@i], 1)) {`n			.@k = inarray(.mr_gid, .mob_gid[.@i]);`n			if (.@k >= 0) {`n				deletearray .mr_gid[.@k], 1;`n				deletearray .mr_dir[.@k], 1;`n				deletearray .mr_wp[.@k], 1;`n			}`n			deletearray .mob_gid[.@i], 1;"
 Rep "			callsub L_Route, .guard_gid[.@i], .@d[UMOB_X], .@d[UMOB_Y], .king_x, .king_y, 5;" "			callsub L_GuardPatrol, .guard_gid[.@i], .@d[UMOB_X], .@d[UMOB_Y];"
 Rep "			callsub L_Route, .adv_gid[.@i], .@d[UMOB_X], .@d[UMOB_Y], .adv_x, .adv_y, 15;" "			callsub L_Patrol, .adv_gid[.@i], .@d[UMOB_X], .@d[UMOB_Y];"
 Rep "			callsub L_Route, .@gid, .@d[UMOB_X], .@d[UMOB_Y], .adv_x, .adv_y, 6;" "			callsub L_Patrol, .@gid, .@d[UMOB_X], .@d[UMOB_Y];"
 Rep "	callsub L_FindCell, .adv_x, .adv_y, 8;" "	.@p = rand(getarraysize(.ptx));`n	callsub L_FindCell, .ptx[.@p], .pty[.@p], 1;"
 Rep "	callsub L_FindCell, .adv_x, .adv_y, 6;" "	.@p = rand(getarraysize(.ptx));`n	callsub L_FindCell, .ptx[.@p], .pty[.@p], 1;"
 Rep "// ---------- 參戰獎勵 ----------" ($subs + "// ---------- 參戰獎勵 ----------")
 "$root repl=$script:n rt=" + ($enc.GetString($enc.GetBytes($script:t)) -eq $script:t)
 [IO.File]::WriteAllText($f,$script:t,$enc) }
fc.exe /b 'C:\Users\adi\Desktop\開服\npc\custom\攻城掠地.txt' 'C:\Users\adi\Desktop\Pandas-1.2.4\npc\custom\攻城掠地.txt' | select -skip 1 -first 1
