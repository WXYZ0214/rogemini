@echo off
setlocal EnableExtensions DisableDelayedExpansion
title Free RO - Clean old files

rem ============================================================
rem  Free RO - CleanWebSprites.bat
rem  Deletes the files / folders listed in DeleteList.txt
rem  (UTF-8, one path per line, relative to the game folder,
rem  lines starting with # are comments).
rem  This file must stay pure ASCII. Paths are only read from
rem  DeleteList.txt by PowerShell.
rem  Safety: no absolute / drive / UNC paths, no .. or wildcards,
rem  must stay inside the game folder, protected items and
rem  links/junctions are never deleted.
rem  A folder containing KEEP_WEB_SPRITES.flag is never touched.
rem ============================================================

echo ============================================================
echo  Free RO - Clean old files
echo ============================================================
echo.
echo This tool deletes old files and folders listed in DeleteList.txt
echo (for example web-only sprite folders the desktop game does not use).
echo.
echo Game folder: "%~dp0"
echo.

cd /d "%~dp0" || goto :err_cd

if not exist "%~dp0freero.exe" goto :err_notgame
if not exist "%~dp0data\sprite\" goto :err_notgame
if exist "%~dp0KEEP_WEB_SPRITES.flag" goto :err_keep
if not exist "%~dp0DeleteList.txt" goto :err_nolist

tasklist /FI "IMAGENAME eq freero.exe" /NH 2>nul | find /I "freero.exe" >nul
if not errorlevel 1 goto :err_running

set "CWS_GAME=%~dp0"
set "CWS_PS=trap {Write-Host ('ERROR: '+$_.Exception.Message); exit 2}; $ErrorActionPreference='Stop'; $mode=$env:CWS_MODE; if(($mode -ne 'check') -and ($mode -ne 'delete')){Write-Host 'ERROR: bad mode.'; exit 2}; $RP=[IO.FileAttributes]::ReparsePoint; $OI=[StringComparison]::OrdinalIgnoreCase; "
set "CWS_PS=%CWS_PS%$g=$env:CWS_GAME; if([string]::IsNullOrEmpty($g)){Write-Host 'ERROR: game folder unknown.'; exit 2}; $g=[IO.Path]::GetFullPath($g); if(-not $g.EndsWith('\')){$g=$g+'\'}; $lst=$g+'DeleteList.txt'; if(-not (Test-Path -LiteralPath $lst -PathType Leaf)){Write-Host 'DeleteList.txt not found. Nothing was deleted.'; exit 3}; "
set "CWS_PS=%CWS_PS%$pDirs=@('data','data\sprite','BGM'); $pTrees=@('System','savedata','AI'); $pNames=@('DATA.INI','clientinfo.xml','sclientinfo.xml','updater_config.ini','local_version.txt','DeleteList.txt','CleanWebSprites.bat','KEEP_WEB_SPRITES.flag'); $pExt=@('.exe','.dll','.grf','.gpf'); "
set "CWS_PS=%CWS_PS%function PN($nm){return (($pNames -contains $nm) -or ($pExt -contains [IO.Path]::GetExtension($nm)))}; function PR($rel){if($pDirs -contains $rel){return $true}; foreach($t in $pTrees){if(($rel -eq $t) -or $rel.StartsWith($t+'\',$OI)){return $true}}; return (PN ([IO.Path]::GetFileName($rel)))}; "
set "CWS_PS=%CWS_PS%function AS($t){$o=''; foreach($ch in $t.ToCharArray()){if(([int]$ch -ge 32) -and ([int]$ch -lt 127)){$o+=$ch}else{$o+='?'}}; return $o}; "
set "CWS_PS=%CWS_PS%function MT($root){$s=[int64]0; $n=[int64]0; $bad=$false; $prot=$false; $st=New-Object System.Collections.Stack; $st.Push((New-Object IO.DirectoryInfo $root)); while($st.Count -gt 0){$d=$st.Pop(); foreach($e in $d.GetFileSystemInfos()){if(($e.Attributes -band $RP) -ne 0){$bad=$true; continue}; if($e -is [IO.DirectoryInfo]){$st.Push($e)}else{if(PN $e.Name){$prot=$true}; $s+=$e.Length; $n++}}}; return @($s,$n,$bad,$prot)}; "
set "CWS_PS=%CWS_PS%function FS($b){if($b -ge 1GB){return ('{0:N2} GB' -f ($b/1GB))}; if($b -ge 1MB){return ('{0:N1} MB' -f ($b/1MB))}; return ('{0:N0} KB' -f ($b/1KB))}; "
set "CWS_PS=%CWS_PS%$lines=[IO.File]::ReadAllLines($lst,[Text.Encoding]::UTF8); $seen=@{}; $k=0; $cnt=0; $any=0; $fail=0; $total=[int64]0; $freed=[int64]0; "
set "CWS_PS=%CWS_PS%foreach($l in $lines){$k++; $raw=$l.Trim().Trim([char]0xFEFF).Trim(); if(($raw -eq '') -or $raw.StartsWith('#')){continue}; $cnt++; $why=''; $full=''; $rel=''; $tag='  [line '+$k+'] '+(AS $raw); "
set "CWS_PS=%CWS_PS%try{$r=$raw.Replace('/','\'); if($r.StartsWith('\')){$why='starts with a slash'}elseif($r.Contains(':')){$why='absolute or drive path'}elseif($r.IndexOfAny([char[]]'*?~') -ge 0){$why='wildcard or short name'}else{foreach($s in $r.TrimEnd('\').Split('\')){if(($s -eq '') -or ($s -eq '.') -or ($s -eq '..')){$why='bad path part'}}}; "
set "CWS_PS=%CWS_PS%if($why -eq ''){$full=[IO.Path]::GetFullPath([IO.Path]::Combine($g,$r.TrimEnd('\'))).TrimEnd('\'); if((-not $full.StartsWith($g,$OI)) -or ($full.Length -le $g.Length)){$why='outside the game folder'}else{$rel=$full.Substring($g.Length); if(PR $rel){$why='protected item'}}}}catch{$why='invalid path'}; "
set "CWS_PS=%CWS_PS%if($why -ne ''){Write-Host ($tag+': skipped (unsafe path) - '+$why); continue}; if($seen.ContainsKey($full)){Write-Host ($tag+': duplicate, skipped'); continue}; $seen[$full]=1; if(-not (Test-Path -LiteralPath $full)){Write-Host ($tag+': not found'); continue}; "
set "CWS_PS=%CWS_PS%$cur=$g.TrimEnd('\'); $lk=$false; foreach($s in $rel.Split('\')){$cur=$cur+'\'+$s; if(((Get-Item -LiteralPath $cur -Force).Attributes -band $RP) -ne 0){$lk=$true}}; if($lk){Write-Host ($tag+': skipped (link or junction)'); continue}; "
set "CWS_PS=%CWS_PS%$isDir=Test-Path -LiteralPath $full -PathType Container; if($isDir){$m=MT $full; if($m[2]){Write-Host ($tag+': skipped (contains links or junctions)'); continue}; if($m[3]){Write-Host ($tag+': skipped (unsafe path) - contains protected files'); continue}}else{$m=@((Get-Item -LiteralPath $full -Force).Length,1,$false,$false)}; "
set "CWS_PS=%CWS_PS%$any++; $total+=$m[0]; if($mode -eq 'check'){Write-Host ($tag+': found, '+$m[1]+' files, '+(FS $m[0])); continue}; Write-Host ($tag+': deleting '+$m[1]+' files, '+(FS $m[0])+' ...'); $ev=@(); Remove-Item -LiteralPath $full -Recurse -Force -ErrorAction SilentlyContinue -ErrorVariable ev; if(Test-Path -LiteralPath $full){Start-Sleep -Seconds 2; Remove-Item -LiteralPath $full -Recurse -Force -ErrorAction SilentlyContinue -ErrorVariable +ev}; "
set "CWS_PS=%CWS_PS%$left=[int64]0; if(Test-Path -LiteralPath $full){if($isDir){$left=(MT $full)[0]}else{$left=$m[0]}}; $freed+=($m[0]-$left); if(Test-Path -LiteralPath $full){Write-Host ($tag+': FAILED, some files could not be deleted, maybe in use. Errors: '+@($ev).Count+', remaining: '+(FS $left)); $fail++}else{Write-Host ($tag+': deleted OK.')}}; "
set "CWS_PS=%CWS_PS%if($cnt -eq 0){Write-Host '  DeleteList.txt has no entries.'}; if($mode -eq 'check'){if($any -eq 0){exit 0}; Write-Host ''; Write-Host ('  Total to free: about '+(FS $total)); exit 10}; Write-Host ''; Write-Host ('  Space freed: '+(FS $freed)); if($fail -gt 0){exit 1}; exit 0"

echo Checking DeleteList.txt, please wait...
echo.
set "CWS_MODE=check"
powershell -NoProfile -ExecutionPolicy Bypass -Command "%CWS_PS%"
set "CWS_RC=%ERRORLEVEL%"
if "%CWS_RC%"=="0" goto :already_clean
if "%CWS_RC%"=="3" goto :end
if not "%CWS_RC%"=="10" goto :err_ps

echo.
echo The items marked "found" above will be PERMANENTLY deleted.
echo Other game files are not touched.
choice /C YN /M "Delete them now"
if errorlevel 2 goto :cancel
if not errorlevel 1 goto :cancel

echo.
echo Deleting, please wait. This can take a few minutes...
echo.
set "CWS_MODE=delete"
powershell -NoProfile -ExecutionPolicy Bypass -Command "%CWS_PS%"
set "CWS_RC=%ERRORLEVEL%"
echo.
if "%CWS_RC%"=="0" goto :done_ok
if "%CWS_RC%"=="1" goto :done_partial
if "%CWS_RC%"=="3" goto :end
goto :err_ps

:done_ok
echo Done. You can start the game normally.
goto :end

:done_partial
echo Some items could not be deleted. Close the game and any program
echo using the game folder, then run this file again.
goto :end

:already_clean
echo.
echo Already clean: nothing to delete.
goto :end

:cancel
echo.
echo Cancelled. Nothing was deleted.
goto :end

:err_cd
echo ERROR: cannot open the game folder. Nothing was deleted.
goto :end

:err_notgame
echo ERROR: freero.exe or data\sprite was not found next to this file.
echo Put this file in your Free RO game folder (where freero.exe is)
echo and run it again. Nothing was deleted.
goto :end

:err_keep
echo This folder has KEEP_WEB_SPRITES.flag, so cleaning is disabled
echo here on purpose. Nothing was deleted.
goto :end

:err_nolist
echo DeleteList.txt not found. Nothing was deleted.
goto :end

:err_running
echo The game (freero.exe) is running. Please close the game first,
echo then run this file again. Nothing was deleted.
goto :end

:err_ps
echo ERROR: the check or delete step failed (code %CWS_RC%).
echo Nothing more was deleted.
goto :end

:end
echo.
endlocal
pause
