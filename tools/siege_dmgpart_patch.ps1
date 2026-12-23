$enc=[Text.Encoding]::GetEncoding(950); $ts=Get-Date -f yyyyMMdd_HHmmss
function Rep($a,$b){ if($script:t.Contains($a)){ $i=$script:t.IndexOf($a); $script:t=$script:t.Substring(0,$i)+$b+$script:t.Substring($i+$a.Length); $script:n++ } else { "MISS: $a" } }
foreach($root in 'C:\Users\adi\Desktop\開服','C:\Users\adi\Desktop\Pandas-1.2.4'){
 $f="$root\npc\custom\攻城掠地.txt"; Copy-Item $f "$f.bak_dmgpart_$ts"; $script:t=[IO.File]::ReadAllText($f,$enc); $script:n=0
 Rep "傷害第 1 名 天賦 +5＋箱 x5；累積 > 10000 另得箱 x1" "傷害第 1 名 天賦 +5＋箱 x5；累積 > 10000 才算參戰（領勝/敗獎勵）"
 Rep "`t.dmg_bonus_min = 10000;`r`n`t.dmg_bonus_box = 1;" "`t// 參戰門檻：累積傷害 > .dmg_bonus_min 才算參戰（取代擊殺 1 隻）`r`n`t.dmg_bonus_min = 10000;"
 Rep "`tcallsub L_IPFilter;`r`n`tcallsub L_Reward" "`tcallsub L_PartFromDmg;`r`n`tcallsub L_IPFilter;`r`n`tcallsub L_Reward"
 Rep "`t`tif (.d_val[.@i] > .dmg_bonus_min) {`r`n`t`t`t.@b += .dmg_bonus_box;`r`n`t`t`t.@bonus_n++;`r`n`t`t}`r`n" ""
 Rep "；累積傷害超過 `" + .dmg_bonus_min + `" 的 `" + .@bonus_n + `" 人各得攻城掠地箱 x`" + .dmg_bonus_box + `"！`"" "！`""
 Rep "// 同 IP 限制：" "// 參戰名單改由傷害決定：累積傷害 > .dmg_bonus_min 的帳號（擊殺不再算）`r`nL_PartFromDmg:`r`n`tdeletearray .p_aid;`r`n`tdeletearray .p_cid;`r`n`t.@c = 0;`r`n`tfor (.@i = 0; .@i < getarraysize(.d_aid); .@i++)`r`n`t`tif (.d_val[.@i] > .dmg_bonus_min) {`r`n`t`t`t.p_aid[.@c] = .d_aid[.@i];`r`n`t`t`t.p_cid[.@c] = .d_cid[.@i];`r`n`t`t`t.@c++;`r`n`t`t}`r`n`treturn;`r`n`r`n// 同 IP 限制："
 Rep "名參戰者（擊殺至少 1 隻攻城怪）" "名參戰者（累積傷害超過 `" + .dmg_bonus_min + `"）"
 Rep "參戰獎勵（擊殺至少 1 隻攻城怪）" "參戰獎勵（累積傷害 > 10000）"
 "$root repl=$script:n"; [IO.File]::WriteAllText($f,$script:t,$enc) }
fc.exe /b 'C:\Users\adi\Desktop\開服\npc\custom\攻城掠地.txt' 'C:\Users\adi\Desktop\Pandas-1.2.4\npc\custom\攻城掠地.txt' | select -skip 1 -first 1
