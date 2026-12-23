# FreeRO map-server watchdog (正式服) - 2026-10-22; soft-freeze 2026-11-11; msglog-stale 2026-11-12
param(
  [string]$TargetExe = 'C:\Users\adi\Desktop\開服\map-server.exe',
  [string]$TaskName  = 'FreeRO_StartLiveMap',
  [int]$Port = 5121,
  [int]$Interval = 30,
  [int]$SoftSampleSec = 20,   # CPU sample window for soft-freeze
  [double]$SoftCpuMin = 0.01, # below this delta over SoftSampleSec => stuck
  [int]$SoftCwMin = 3,        # CLOSE_WAIT threshold (avoid killing idle healthy map)
  [int]$MsgStaleMin = 10,     # map-msg_log no write + CPU stuck => soft-freeze (no CW needed)
  [int]$GraceMin = 3,         # minutes after map start before soft-freeze checks
  [switch]$DryRun,     # no restart, no Discord; log only
  [switch]$Once,       # one check round
  [switch]$IgnoreMaint # ignore maint window
)
$ErrorActionPreference = 'Continue'
$Base    = 'C:\Users\adi\Desktop\開服'
$LogFile = Join-Path $Base 'log\watchdog.log'
$Flag    = Join-Path $Base 'watchdog_pause.flag'
$MsgLog  = Join-Path $Base 'log\map-msg_log.log'
$BotDir  = 'C:\Users\adi\Desktop\dc機器人'
$Channel = '1533617279789568110'
$MsgOk   = '【伺服器自動恢復】伺服器剛剛發生異常，已經自動重新啟動完成，請大家重新登入遊戲。造成不便非常抱歉！'
$MsgHalt = '【伺服器異常】伺服器短時間內多次異常，已暫停自動重啟，管理員正在人工處理中，請稍候。'

function Log($m){ $line = '{0} {1}{2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $(if($DryRun){'[DRYRUN] '}else{''}), $m
  Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8 }

# only one instance (DryRun uses different mutex)
$mname = if($DryRun){'Global\FreeRO_WatchdogMap_dry'}else{'Global\FreeRO_WatchdogMap'}
$mutex = New-Object System.Threading.Mutex($false, $mname)
if(-not $mutex.WaitOne(0)){ Log '已有另一個守護在跑，本次結束'; exit 0 }

function InMaint { if($IgnoreMaint){return $false}; $t=(Get-Date).TimeOfDay
  return ($t -ge [TimeSpan]'17:55:00' -and $t -lt [TimeSpan]'18:30:00') }
function GetMapProc {
  Get-Process -Name ([IO.Path]::GetFileNameWithoutExtension($TargetExe)) -EA 0 |
    Where-Object { $_.Path -eq $TargetExe }
}
function MapAlive { [bool](GetMapProc) }
function PortUp { [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -EA 0) }
function GetMsgLogAgeMin {
  if(-not (Test-Path -LiteralPath $MsgLog)){ return $null }
  return ((Get-Date) - (Get-Item -LiteralPath $MsgLog).LastWriteTime).TotalMinutes
}
function Post($text){
  if($DryRun){ Log "（乾跑）會發 Discord：$text"; return }
  $tmp = Join-Path $env:TEMP ('wd_msg_{0}.txt' -f (Get-Random))
  [IO.File]::WriteAllText($tmp, $text, (New-Object Text.UTF8Encoding($false)))
  Push-Location $BotDir
  try { $o = & node post_msg.js $Channel $tmp 2>&1 | Select-Object -First 1; $c = ("$o" -split " ")[0] } finally { Pop-Location; Remove-Item $tmp -EA 0 }
  Log "Discord 公告已送出（HTTP=$c）"
}
function CrashInfo {
  if(Test-Path -LiteralPath $MsgLog){
    $last = Get-Content -LiteralPath $MsgLog -Tail 5 -Encoding Default
    $fi = Get-Item -LiteralPath $MsgLog
    Log ("map-msg_log.log 最後更新 {0}，最後幾行：" -f $fi.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
    foreach($l in $last){ Log "  | $l" } }
}
# Soft-freeze: process alive but main loop stuck.
# Path A: CPU frozen + CLOSE_WAIT pileup (players abandoning).
# Path B: CPU frozen + map-msg_log stale (catches quiet-hour freezes before CW>=3).
# Do NOT treat low-CPU idle healthy map as freeze unless MsgLog also stale OR CW piled.
function Test-SoftFrozen {
  $p = GetMapProc
  if(-not $p){ return $false }
  if(((Get-Date) - $p.StartTime).TotalMinutes -lt $GraceMin){ return $false }
  if(-not (PortUp)){ return $false }
  $cpu1 = $p.CPU
  $cw1 = @(Get-NetTCPConnection -OwningProcess $p.Id -State CloseWait -EA 0).Count
  Start-Sleep -Seconds $SoftSampleSec
  $p2 = Get-Process -Id $p.Id -EA 0
  if(-not $p2 -or $p2.Path -ne $TargetExe){ return $false }
  $delta = $p2.CPU - $cpu1
  $cw2 = @(Get-NetTCPConnection -OwningProcess $p2.Id -State CloseWait -EA 0).Count
  $age = GetMsgLogAgeMin
  $cpuStuck = ($delta -lt $SoftCpuMin)
  if(-not $cpuStuck){
    # Remind only: log stopped but CPU still moving (rate-limit ~ once per MsgStaleMin)
    if(($null -ne $age) -and ($age -ge $MsgStaleMin)){
      $now = Get-Date
      if((-not $script:lastStaleWarn) -or (($now - $script:lastStaleWarn).TotalMinutes -ge $MsgStaleMin)){
        $script:lastStaleWarn = $now
        Log ("提醒：map-msg_log 已 {0:N1} 分鐘未更新，但 CPU 仍在動（delta={1:N4}/{2}s CW={3}）— 先不重開" -f $age, $delta, $SoftSampleSec, $cw2)
      }
    }
    return $false
  }
  if($cw2 -ge $SoftCwMin){
    Log ("軟假死簽名(CW)：PID={0} CPU delta={1:N4}/{2}s CW={3}->{4}" -f $p2.Id, $delta, $SoftSampleSec, $cw1, $cw2)
    return $true
  }
  if(($null -ne $age) -and ($age -ge $MsgStaleMin)){
    Log ("軟假死簽名(MsgLog)：PID={0} CPU delta={1:N4}/{2}s CW={3} map-msg_log 停更 {4:N1} 分（門檻 {5}）" -f $p2.Id, $delta, $SoftSampleSec, $cw2, $age, $MsgStaleMin)
    return $true
  }
  return $false
}
function KillTargetMap {
  $p = GetMapProc
  if(-not $p){ return }
  Log ("結束假死／當機 map PID={0}（僅目標路徑）" -f $p.Id)
  if(-not $DryRun){ Stop-Process -Id $p.Id -Force -EA 0; Start-Sleep 2 }
}
function TryRestart([string]$reason){
  if(InMaint){ Log "$reason，但在維護時段 17:55~18:30，不動作"; return }
  Log $reason
  CrashInfo
  $now=Get-Date
  $script:restarts.RemoveAll({ param($x) $x -lt $now.AddMinutes(-30) }) | Out-Null
  if($script:restarts.Count -ge 3){
    $script:halted=$true
    Log '30 分鐘內已重開 3 次，停止自動重開，需要人工處理'
    Post $MsgHalt
    return
  }
  $script:restarts.Add($now)
  KillTargetMap
  if($DryRun){ Log "（乾跑）會執行 Start-ScheduledTask $TaskName" }
  else { Start-ScheduledTask -TaskName $TaskName; Log "已執行 Start-ScheduledTask $TaskName" }
  $ok=$false
  for($i=0;$i -lt 24 -and -not $DryRun;$i++){
    Start-Sleep 5
    if((MapAlive) -and (PortUp)){ $ok=$true; break }
  }
  if($ok -or $DryRun){ Log "重開成功（埠 $Port 已在聽：$ok）"; Post $MsgOk }
  else { Log "重開後 120 秒內埠 $Port 沒開始聽，下一輪再檢查" }
}

$restarts = New-Object System.Collections.Generic.List[datetime]
$halted = $false; $haltSeenFlag = $false; $lastStaleWarn = $null
Log "守護啟動 PID=$PID 目標=$TargetExe SoftSample=${SoftSampleSec}s SoftCwMin=$SoftCwMin MsgStaleMin=$MsgStaleMin GraceMin=$GraceMin"
while($true){
  try {
    $paused = Test-Path -LiteralPath $Flag
    if($halted){
      if($paused){ $haltSeenFlag = $true }
      elseif($haltSeenFlag -or (InMaint)){ $halted=$false; $haltSeenFlag=$false; $restarts.Clear(); Log '解除停止狀態，恢復自動重開' }
    }
    if(-not $paused -and -not $halted){
      if(-not (MapAlive)){
        TryRestart '偵測到 map-server 不在（當機）'
      } elseif(Test-SoftFrozen){
        TryRestart '偵測到 map-server 軟假死（CPU 卡住＋CLOSE_WAIT／MsgLog停更）'
      }
    }
  } catch { Log "錯誤：$($_.Exception.Message)" }
  if($Once){ break }
  Start-Sleep $Interval
}