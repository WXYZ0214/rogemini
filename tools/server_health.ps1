# FreeRO live-server health check / recover (Discord bot + CLI)
# Path-scoped to C:\Users\adi\Desktop\開服 only. Does NOT touch ROWEB / Pandas.
# 2026-11-14 soft-freeze dump before kill (log\dumps); check-mode soft_freeze → dump+map-only restart
# 2026-11-13 主人定案：
#   - Mode check（定期自檢）：一般只偵測／log，不 start／restart；all_down 不冷啟動
#     例外：map soft_freeze → 先 dump → 只重啟 map（不動 login／char／web）
#   - Mode recover（僅 /無法連線）：四端都沒開 → 不啟動，回「目前伺服器正在維護中」
#     有開但異常 → 重啟，回「伺服器重新啟動中」；正常 →「目前伺服器無異常」
param(
  [ValidateSet('check','recover')][string]$Mode = 'check',
  [switch]$Json,
  [switch]$DryRun,
  [switch]$IgnoreMaint,
  [int]$ConfirmWaitSec = 8,
  [int]$SoftSampleSec = 15,
  [double]$SoftCpuMin = 0.01,
  [int]$SoftCwMin = 3,
  [int]$MsgStaleMin = 10,
  [int]$GraceMin = 3,
  [int]$RestartWindowMin = 30,
  [int]$MaxRestarts = 3,
  [int]$WaitUpSec = 90
)
$ErrorActionPreference = 'Continue'
$Base = 'C:\Users\adi\Desktop\開服'
$LogFile = Join-Path $Base 'log\bot_health.log'
$StateFile = Join-Path $Base 'log\bot_health_state.json'
$Flag = Join-Path $Base 'watchdog_pause.flag'
$MsgLog = Join-Path $Base 'log\map-msg_log.log'
$BotDir = 'C:\Users\adi\Desktop\dc機器人'
$AnnounceChannel = '1533617279789568110'
$MsgOk = '目前伺服器無異常'
$MsgAllDown = '目前伺服器正在維護中'
$MsgRestart = '伺服器重新啟動中'
$MsgHalt = '【伺服器異常】短時間內多次自動重啟，已暫停自動恢復，請管理員人工處理。'

$Services = @(
  @{ Key='login'; Exe='login-server.exe'; Port=6900; Title='FreeRO-login'; Task='' },
  @{ Key='char';  Exe='char-server.exe';  Port=6121; Title='FreeRO-char';  Task='' },
  @{ Key='map';   Exe='map-server.exe';   Port=5121; Title='FreeRO-map';   Task='FreeRO_StartLiveMap' },
  @{ Key='web';   Exe='web-server.exe';   Port=3000; Title='FreeRO-web';   Task='' }
)

function Log([string]$m) {
  $line = '{0} {1}{2}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $(if ($DryRun) { '[DRYRUN] ' } else { '' }), $m
  try {
    $dir = Split-Path $LogFile -Parent
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    Add-Content -LiteralPath $LogFile -Value $line -Encoding UTF8
  } catch {}
}
function InMaint {
  if ($IgnoreMaint) { return $false }
  $t = (Get-Date).TimeOfDay
  return ($t -ge [TimeSpan]'17:55:00' -and $t -lt [TimeSpan]'18:30:00')
}
function GetProc([string]$exeName) {
  $full = [IO.Path]::GetFullPath((Join-Path $Base $exeName))
  Get-CimInstance Win32_Process -EA 0 |
    Where-Object {
      $_.Name -eq $exeName -and
      $_.ExecutablePath -and
      ([IO.Path]::GetFullPath($_.ExecutablePath) -ieq $full)
    } |
    Select-Object -First 1
}
function PortUp([int]$port) {
  return [bool](Get-NetTCPConnection -LocalPort $port -State Listen -EA 0)
}
function GetMsgLogAgeMin {
  if (-not (Test-Path -LiteralPath $MsgLog)) { return $null }
  return ((Get-Date) - (Get-Item -LiteralPath $MsgLog).LastWriteTime).TotalMinutes
}
function LoadState {
  $st = [ordered]@{ restarts = @(); halted = $false }
  if (Test-Path -LiteralPath $StateFile) {
    try {
      $j = Get-Content -LiteralPath $StateFile -Raw -Encoding UTF8 | ConvertFrom-Json
      $st.halted = [bool]$j.halted
      $st.restarts = @($j.restarts | ForEach-Object { [datetime]$_ })
    } catch {}
  }
  return $st
}
function SaveState($st) {
  $obj = @{
    halted = [bool]$st.halted
    restarts = @($st.restarts | ForEach-Object { $_.ToString('o') })
    updated = (Get-Date).ToString('o')
  }
  $json = $obj | ConvertTo-Json -Compress
  [IO.File]::WriteAllText($StateFile, $json, (New-Object Text.UTF8Encoding($false)))
}
function PostDiscord([string]$text) {
  if ($DryRun) { Log "would Discord: $text"; return }
  if (-not (Test-Path -LiteralPath (Join-Path $BotDir 'post_msg.js'))) { Log 'post_msg.js missing'; return }
  $tmp = Join-Path $env:TEMP ('bh_msg_{0}.txt' -f (Get-Random))
  [IO.File]::WriteAllText($tmp, $text, (New-Object Text.UTF8Encoding($false)))
  Push-Location $BotDir
  try {
    $o = & node post_msg.js $AnnounceChannel $tmp 2>&1 | Select-Object -First 1
    $c = ("$o" -split ' ')[0]
  } finally {
    Pop-Location
    Remove-Item $tmp -EA 0
  }
  Log "Discord HTTP=$c"
}
function SnapshotOne($svc) {
  $p = GetProc $svc.Exe
  $listen = PortUp $svc.Port
  $procId = if ($p) { [int]$p.ProcessId } else { $null }
  $status = 'ok'
  if (-not $p) { $status = 'down' }
  elseif (-not $listen) { $status = 'port_down' }
  return [ordered]@{
    key = $svc.Key
    exe = $svc.Exe
    port = $svc.Port
    proc = [bool]$p
    listen = $listen
    pid = $procId
    status = $status
  }
}
function Test-MapSoftFrozen {
  $svc = $Services | Where-Object { $_.Key -eq 'map' } | Select-Object -First 1
  $full = [IO.Path]::GetFullPath((Join-Path $Base $svc.Exe))
  $cim = GetProc $svc.Exe
  if (-not $cim) { return $false }
  $p = Get-Process -Id $cim.ProcessId -EA 0
  if (-not $p) { return $false }
  if ($p.Path -and ([IO.Path]::GetFullPath($p.Path) -ine $full)) { return $false }
  if (((Get-Date) - $p.StartTime).TotalMinutes -lt $GraceMin) { return $false }
  if (-not (PortUp $svc.Port)) { return $false }
  $cpu1 = $p.CPU
  $cw1 = @(Get-NetTCPConnection -OwningProcess $p.Id -State CloseWait -EA 0).Count
  Start-Sleep -Seconds $SoftSampleSec
  $p2 = Get-Process -Id $p.Id -EA 0
  if (-not $p2) { return $false }
  if ($p2.Path -and ([IO.Path]::GetFullPath($p2.Path) -ine $full)) { return $false }
  $delta = $p2.CPU - $cpu1
  $cw2 = @(Get-NetTCPConnection -OwningProcess $p2.Id -State CloseWait -EA 0).Count
  $age = GetMsgLogAgeMin
  $cpuStuck = ($delta -lt $SoftCpuMin)
  if (-not $cpuStuck) { return $false }
  if ($cw2 -ge $SoftCwMin) {
    Log ("soft-freeze CW: PID={0} cpuDelta={1:N4}/{2}s CW={3}->{4}" -f $p2.Id, $delta, $SoftSampleSec, $cw1, $cw2)
    return $true
  }
  if (($null -ne $age) -and ($age -ge $MsgStaleMin)) {
    Log ("soft-freeze MsgLog: PID={0} cpuDelta={1:N4}/{2}s age={3:N1}m" -f $p2.Id, $delta, $SoftSampleSec, $age)
    return $true
  }
  return $false
}
function Get-Health([switch]$IncludeSoft) {
  $map = [ordered]@{}
  foreach ($svc in $Services) {
    $map[$svc.Key] = SnapshotOne $svc
  }
  if ($IncludeSoft -and $map['map'].status -eq 'ok') {
    if (Test-MapSoftFrozen) {
      $map['map'].status = 'soft_freeze'
    }
  }
  $issues = @($map.Values | Where-Object { $_.status -ne 'ok' })
  return [ordered]@{
    services = $map
    healthy = ($issues.Count -eq 0)
    issues = @($issues | ForEach-Object { '{0}:{1}' -f $_.key, $_.status })
  }
}
function Confirm-Issues([string[]]$issueKeys, [switch]$IncludeSoft) {
  if (-not $issueKeys -or $issueKeys.Count -eq 0) { return @() }
  Start-Sleep -Seconds $ConfirmWaitSec
  $h2 = Get-Health -IncludeSoft:$IncludeSoft
  $still = @()
  foreach ($k in $issueKeys) {
    if ($h2.services[$k].status -ne 'ok') { $still += $k }
  }
  return $still
}

function Resolve-ProcdumpPath {
  foreach ($c in @('procdump64.exe','procdump.exe')) {
    $cmd = Get-Command $c -EA 0
    if ($cmd -and $cmd.Source) { return [string]$cmd.Source }
    $local = Join-Path $Base ("tools\{0}" -f $c)
    if (Test-Path -LiteralPath $local) { return $local }
  }
  return $null
}
function Ensure-Procdump {
  $existing = Resolve-ProcdumpPath
  if ($existing) { return $existing }
  if ($DryRun) {
    Log 'would try download procdump to tools'
    return $null
  }
  $toolsDir = Join-Path $Base 'tools'
  $zip = Join-Path $toolsDir 'Procdump.zip'
  try {
    if (-not (Test-Path -LiteralPath $toolsDir)) {
      New-Item -ItemType Directory -Path $toolsDir -Force | Out-Null
    }
    Log 'procdump missing; downloading Sysinternals Procdump.zip ...'
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    Invoke-WebRequest -Uri 'https://download.sysinternals.com/files/Procdump.zip' -OutFile $zip -UseBasicParsing -TimeoutSec 90
    Expand-Archive -LiteralPath $zip -DestinationPath $toolsDir -Force
    $found = Resolve-ProcdumpPath
    if ($found) {
      Log ("procdump ready: {0}" -f $found)
      return $found
    }
    Log 'procdump zip extracted but exe not found'
  } catch {
    Log ("procdump download/install fail: {0}" -f $_.Exception.Message)
  }
  return $null
}
function Write-DumpSidecar([string]$dmpPathOrNull, [string]$body) {
  try {
    $dumpDir = Join-Path $Base 'log\dumps'
    if (-not (Test-Path -LiteralPath $dumpDir)) {
      New-Item -ItemType Directory -Path $dumpDir -Force | Out-Null
    }
    $note = if ($dmpPathOrNull) {
      [IO.Path]::ChangeExtension($dmpPathOrNull, '.txt')
    } else {
      Join-Path $dumpDir ("map-server_softfreeze_{0}_FAILED.txt" -f (Get-Date -Format 'yyyyMMdd_HHmmss'))
    }
    [IO.File]::WriteAllText($note, $body, (New-Object Text.UTF8Encoding($false)))
    return $note
  } catch {
    Log ("dump sidecar fail: {0}" -f $_.Exception.Message)
    return $null
  }
}
function Dump-MapBeforeKill([int]$ProcessId) {
  # Soft-freeze dump before kill; failure must never block restart.
  # Returns [ordered]@{ ok; path; method; note; message }
  $res = [ordered]@{ ok = $false; path = $null; method = $null; note = $null; message = '' }
  if ($ProcessId -le 0) {
    $res.message = 'dump skip: invalid PID'
    Log $res.message
    $res.note = Write-DumpSidecar $null ("FAIL`r`n{0}`r`nPID invalid`r`n" -f (Get-Date -Format 'o'))
    return $res
  }
  $dumpDir = Join-Path $Base 'log\dumps'
  try {
    if (-not (Test-Path -LiteralPath $dumpDir)) {
      New-Item -ItemType Directory -Path $dumpDir -Force | Out-Null
    }
  } catch {
    $res.message = ("dump dir fail: {0}" -f $_.Exception.Message)
    Log $res.message
    return $res
  }
  $stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
  $out = Join-Path $dumpDir ("map-server_softfreeze_{0}_PID{1}.dmp" -f $stamp, $ProcessId)
  if ($DryRun) {
    $res.message = ("would dump PID={0} -> {1}" -f $ProcessId, $out)
    Log $res.message
    $res.path = $out
    $res.method = 'dryrun'
    $res.note = Write-DumpSidecar $out ("DRYRUN`r`nwould dump PID={0}`r`npath={1}`r`n" -f $ProcessId, $out)
    return $res
  }
  $lines = New-Object System.Collections.Generic.List[string]
  $lines.Add(("time={0}" -f (Get-Date -Format 'o')))
  $lines.Add(("pid={0}" -f $ProcessId))
  $lines.Add(("target={0}" -f $out))

  # 1) Sysinternals procdump (PATH / tools / optional download)
  try {
    $procdump = Ensure-Procdump
    if ($procdump) {
      $p = Start-Process -FilePath $procdump -ArgumentList @('-accepteula','-ma',"$ProcessId",$out) -Wait -PassThru -WindowStyle Hidden -EA Stop
      if ((Test-Path -LiteralPath $out) -and ((Get-Item -LiteralPath $out).Length -gt 0)) {
        $len = (Get-Item -LiteralPath $out).Length
        $msg = ("dump ok(procdump) PID={0} size={1} path={2}" -f $ProcessId, $len, $out)
        Log $msg
        $lines.Add("result=OK method=procdump size=$len")
        $res.ok = $true
        $res.path = $out
        $res.method = 'procdump'
        $res.message = $msg
        $res.note = Write-DumpSidecar $out ($lines -join "`r`n")
        return $res
      } else {
        $ec = if ($p) { $p.ExitCode } else { 'n/a' }
        $fail = ("dump procdump exit={0} missing/empty" -f $ec)
        Log $fail
        $lines.Add($fail)
      }
    } else {
      $lines.Add('procdump unavailable')
      Log 'dump procdump unavailable; try fallbacks'
    }
  } catch {
    $fail = ("dump procdump fail: {0}" -f $_.Exception.Message)
    Log $fail
    $lines.Add($fail)
  }

  # 2) MiniDumpWriteDump (dbghelp)
  try {
    if (-not ('FreeRoMiniDump' -as [type])) {
      Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class FreeRoMiniDump {
  [DllImport("dbghelp.dll", SetLastError=true, CallingConvention=CallingConvention.StdCall)]
  public static extern bool MiniDumpWriteDump(IntPtr hProcess, uint ProcessId, IntPtr hFile, int DumpType, IntPtr ExceptionParam, IntPtr UserStreamParam, IntPtr CallbackParam);
  [DllImport("kernel32.dll", SetLastError=true)]
  public static extern IntPtr OpenProcess(uint access, bool inherit, uint pid);
  [DllImport("kernel32.dll", SetLastError=true)]
  public static extern bool CloseHandle(IntPtr handle);
}
'@
    }
    $hProc = [FreeRoMiniDump]::OpenProcess([uint32]0x1F0FFF, $false, [uint32]$ProcessId)
    if ($hProc -eq [IntPtr]::Zero) {
      $fail = ("dump OpenProcess fail PID={0} err={1}" -f $ProcessId, [Runtime.InteropServices.Marshal]::GetLastWin32Error())
      Log $fail
      $lines.Add($fail)
    } else {
      $fs = [IO.File]::Open($out, [IO.FileMode]::Create, [IO.FileAccess]::Write, [IO.FileShare]::None)
      try {
        # 2 = MiniDumpWithFullMemory
        $ok = [FreeRoMiniDump]::MiniDumpWriteDump($hProc, [uint32]$ProcessId, $fs.SafeFileHandle.DangerousGetHandle(), 2, [IntPtr]::Zero, [IntPtr]::Zero, [IntPtr]::Zero)
        $len = $fs.Length
        if ($ok -and $len -gt 0) {
          $msg = ("dump ok(MiniDumpWriteDump) PID={0} size={1} path={2}" -f $ProcessId, $len, $out)
          Log $msg
          $lines.Add("result=OK method=MiniDumpWriteDump size=$len")
          $res.ok = $true
          $res.path = $out
          $res.method = 'MiniDumpWriteDump'
          $res.message = $msg
          $res.note = Write-DumpSidecar $out ($lines -join "`r`n")
          return $res
        } else {
          $fail = ("dump MiniDumpWriteDump fail PID={0} ok={1} err={2}" -f $ProcessId, $ok, [Runtime.InteropServices.Marshal]::GetLastWin32Error())
          Log $fail
          $lines.Add($fail)
        }
      } finally {
        $fs.Dispose()
        [void][FreeRoMiniDump]::CloseHandle($hProc)
      }
      if (-not $res.ok -and (Test-Path -LiteralPath $out)) {
        try { if ((Get-Item -LiteralPath $out).Length -eq 0) { Remove-Item -LiteralPath $out -Force -EA 0 } } catch {}
      }
    }
  } catch {
    $fail = ("dump MiniDumpWriteDump exception: {0}" -f $_.Exception.Message)
    Log $fail
    $lines.Add($fail)
  }

  # 3) comsvcs.dll MiniDump fallback
  try {
    $arg = 'C:\Windows\System32\comsvcs.dll, MiniDump {0} "{1}" full' -f $ProcessId, $out
    $p = Start-Process -FilePath 'rundll32.exe' -ArgumentList $arg -Wait -PassThru -WindowStyle Hidden -EA Stop
    if ((Test-Path -LiteralPath $out) -and ((Get-Item -LiteralPath $out).Length -gt 0)) {
      $len = (Get-Item -LiteralPath $out).Length
      $msg = ("dump ok(comsvcs) PID={0} size={1} path={2}" -f $ProcessId, $len, $out)
      Log $msg
      $lines.Add("result=OK method=comsvcs size=$len")
      $res.ok = $true
      $res.path = $out
      $res.method = 'comsvcs'
      $res.message = $msg
      $res.note = Write-DumpSidecar $out ($lines -join "`r`n")
      return $res
    } else {
      $ec = if ($p) { $p.ExitCode } else { 'n/a' }
      $fail = ("dump comsvcs fail exit={0}" -f $ec)
      Log $fail
      $lines.Add($fail)
    }
  } catch {
    $fail = ("dump comsvcs exception: {0}" -f $_.Exception.Message)
    Log $fail
    $lines.Add($fail)
  }

  $res.message = ("dump failed all methods PID={0}; continue restart" -f $ProcessId)
  Log $res.message
  $lines.Add('result=FAIL all methods; restart continues')
  $res.note = Write-DumpSidecar $out ($lines -join "`r`n")
  return $res
}

function KillExe([string]$exeName) {
  $p = GetProc $exeName
  if (-not $p) { return }
  Log ("kill {0} PID={1} (path-scoped)" -f $exeName, $p.ProcessId)
  if (-not $DryRun) {
    Stop-Process -Id $p.ProcessId -Force -EA 0
    Start-Sleep 2
  }
}
function StartExe($svc) {
  if (GetProc $svc.Exe) {
    Log ("{0} already running, skip start" -f $svc.Exe)
    return
  }
  Log ("start {0}" -f $svc.Exe)
  if ($DryRun) { return }
  if ($svc.Task) {
    try {
      Start-ScheduledTask -TaskName $svc.Task -EA Stop
      Log ("Start-ScheduledTask {0}" -f $svc.Task)
      return
    } catch {
      Log ("task {0} failed: {1}; fallback cmd start" -f $svc.Task, $_.Exception.Message)
    }
  }
  $arg = '/c start "{0}" cmd /k "title {0} && {1}"' -f $svc.Title, $svc.Exe
  Start-Process -FilePath 'cmd.exe' -ArgumentList $arg -WorkingDirectory $Base | Out-Null
}
function WaitUp($svc, [int]$sec) {
  $deadline = (Get-Date).AddSeconds($sec)
  while ((Get-Date) -lt $deadline) {
    if ($DryRun) { return $true }
    $s = SnapshotOne $svc
    if ($s.proc -and $s.listen) { return $true }
    Start-Sleep 3
  }
  return $false
}
function CanRestart([ref]$st) {
  $now = Get-Date
  $st.Value.restarts = @($st.Value.restarts | Where-Object { $_ -gt $now.AddMinutes(-$RestartWindowMin) })
  if ($st.Value.halted) { return $false }
  if ($st.Value.restarts.Count -ge $MaxRestarts) {
    $st.Value.halted = $true
    SaveState $st.Value
    return $false
  }
  return $true
}
function RegisterRestart([ref]$st) {
  $list = [System.Collections.ArrayList]@($st.Value.restarts)
  [void]$list.Add((Get-Date))
  $st.Value.restarts = @($list)
  SaveState $st.Value
}
function Apply-DumpToResult($result, $dumpRes) {
  if (-not $dumpRes) { return }
  $result.dump_ok = [bool]$dumpRes.ok
  $result.dump_path = $dumpRes.path
  $result.dump_method = $dumpRes.method
  $result.dump_note = $dumpRes.note
  if ($dumpRes.message) { $result.dump_message = $dumpRes.message }
}
function Restart-MapAfterSoftFreeze([ref]$st, $snap, [switch]$Announce) {
  # dump → kill map only → start map. Never touches login/char/web.
  $pack = [ordered]@{
    halted = $false
    dump = $null
    actions = @()
    up = $false
  }
  if (-not (CanRestart $st)) {
    $pack.halted = $true
    return $pack
  }
  if ($Announce) { PostDiscord $MsgRestart }
  $dumpPid = if ($snap -and $snap.pid) { [int]$snap.pid } else { 0 }
  $dumpRes = $null
  try { $dumpRes = Dump-MapBeforeKill $dumpPid } catch {
    Log ("dump wrapper fail: {0}" -f $_.Exception.Message)
    $dumpRes = [ordered]@{ ok=$false; path=$null; method=$null; note=$null; message=$_.Exception.Message }
  }
  $pack.dump = $dumpRes
  $svc = $Services | Where-Object { $_.Key -eq 'map' } | Select-Object -First 1
  KillExe $svc.Exe
  StartExe $svc
  $up = WaitUp $svc $WaitUpSec
  $tag = if ($up) { 'ok' } else { 'pending' }
  $pack.actions = @("map:restarted($tag)")
  $pack.up = $up
  RegisterRestart $st
  return $pack
}

# ---- main ----
$mutex = $null
try {
  $mutex = New-Object System.Threading.Mutex($false, 'Global\FreeRO_BotServerHealth')
  if (-not $mutex.WaitOne(0)) {
    $busy = [ordered]@{
      ok = $false
      action = 'busy'
      summary = '另一個健康檢查／恢復正在進行，請稍後再試'
      services = @{}
      actions_taken = @()
      note_roweb = 'ROWEB（:3338）不在此腳本管理範圍'
    }
    if ($Json) { $busy | ConvertTo-Json -Depth 6 -Compress; exit 2 }
    Write-Output $busy.summary; exit 2
  }

  Log "mode=$Mode DryRun=$DryRun"
  $st = LoadState
  # clear halt if pause flag was toggled or maint ended
  if ($st.halted -and ((Test-Path -LiteralPath $Flag) -eq $false) -and -not (InMaint)) {
    # keep halted until admin clears state or places then removes pause flag
  }
  if ((Test-Path -LiteralPath $Flag) -and $st.halted) {
    # after pause flag removed elsewhere we allow reset when flag gone + next recover with -IgnoreMaint not needed
  }

  # First pass (no soft sample yet for speed on down detection)
  $h1 = Get-Health
  $needSoft = ($h1.services['map'].status -eq 'ok')
  if ($needSoft) {
    if (Test-MapSoftFrozen) {
      $h1.services['map'].status = 'soft_freeze'
      $h1.healthy = $false
      $h1.issues = @($h1.services.Values | Where-Object { $_.status -ne 'ok' } | ForEach-Object { '{0}:{1}' -f $_.key, $_.status })
    }
  }

  $result = [ordered]@{
    ok = $h1.healthy
    action = 'none'
    summary = ''
    services = $h1.services
    issues = $h1.issues
    actions_taken = @()
    dump_ok = $null
    dump_path = $null
    dump_method = $null
    dump_note = $null
    note_roweb = 'ROWEB（瀏覽器客戶端 :3338）不由此指令重啟；僅管理開服 web-server.exe(:3000)'
  }

  function Test-AllDown($svcMap) {
    $vals = @($svcMap.Values)
    if ($vals.Count -eq 0) { return $false }
    return (@($vals | Where-Object { $_.status -ne 'down' }).Count -eq 0)
  }

  if ($Mode -eq 'check') {
    # detect-only by default；例外：map soft_freeze → dump + 只重啟 map
    if ($h1.healthy) {
      $result.summary = $MsgOk
    } elseif (Test-AllDown $h1.services) {
      $result.action = 'all_down'
      $result.summary = $MsgAllDown
      Log ("check all_down (detect-only): {0}" -f ($h1.issues -join ', '))
    } elseif ($h1.services['map'].status -eq 'soft_freeze') {
      # Soft-freeze auto path (scheduled check exception)
      if (Test-Path -LiteralPath $Flag) {
        $result.action = 'detect'
        $result.summary = '偵測到 map soft_freeze，但已放置 watchdog_pause.flag，跳過自動 dump／重啟'
        Log $result.summary
      } elseif (InMaint) {
        $result.action = 'detect'
        $result.summary = '偵測到 map soft_freeze，維護時段 17:55–18:30 只告警不動作'
        Log $result.summary
      } else {
        $confirmed = Confirm-Issues -issueKeys @('map') -IncludeSoft
        if ($confirmed -notcontains 'map') {
          $result.ok = $true
          $result.action = 'none'
          $result.summary = '第一次偵測到 map soft_freeze，但複檢已恢復，不重啟'
          $h3 = Get-Health
          $result.services = $h3.services
          $result.issues = $h3.issues
          Log $result.summary
        } else {
          $hNow = Get-Health
          if ($hNow.services['map'].status -eq 'ok') {
            if (Test-MapSoftFrozen) { $hNow.services['map'].status = 'soft_freeze' }
          }
          $result.services = $hNow.services
          $result.issues = @($hNow.services.Values | Where-Object { $_.status -ne 'ok' } | ForEach-Object { '{0}:{1}' -f $_.key, $_.status })
          if ($hNow.services['map'].status -ne 'soft_freeze') {
            $result.action = 'detect'
            $result.summary = '複檢後 map 不再是 soft_freeze，僅告警：' + ($result.issues -join ', ')
            Log $result.summary
          } else {
            $stRef = [ref]$st
            $pack = Restart-MapAfterSoftFreeze -st $stRef -snap $hNow.services['map'] -Announce
            if ($pack.halted) {
              $result.action = 'halted'
              $result.summary = ("{0} 分鐘內已自動恢復 {1} 次，已暫停。異常：map soft_freeze" -f $RestartWindowMin, $MaxRestarts)
              PostDiscord $MsgHalt
            } else {
              Apply-DumpToResult $result $pack.dump
              $hFinal = Get-Health
              # 其他端異常仍只報，不動作
              $result.services = $hFinal.services
              $result.issues = @($hFinal.services.Values | Where-Object { $_.status -ne 'ok' } | ForEach-Object { '{0}:{1}' -f $_.key, $_.status })
              $result.actions_taken = @($pack.actions)
              $mapOk = ($hFinal.services['map'].status -eq 'ok')
              $result.ok = $mapOk
              $result.action = $(if ($mapOk) { 'soft_freeze_recovered' } else { 'partial' })
              $dumpHint = if ($result.dump_path) { ' dump=' + $result.dump_path } elseif ($result.dump_ok -eq $false) { ' dump=FAIL' } else { '' }
              $result.summary = $MsgRestart + '（定期自檢｜map soft_freeze 僅重啟 map）' + $dumpHint + '：' + ($pack.actions -join ', ') + '；map健康=' + $mapOk
              Log $result.summary
            }
          }
        }
      }
    } else {
      $result.action = 'detect'
      $result.summary = '偵測到異常（僅告警不自動重啟）：' + ($h1.issues -join ', ')
      Log ("check detect-only: {0}" -f $result.summary)
    }
    if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }
    else { Write-Output $result.summary; $h1.issues | ForEach-Object { Write-Output $_ } }
    exit $(if ($result.ok) { 0 } else { 1 })
  }

  # recover（僅應由 /無法連線 觸發）
  if (Test-Path -LiteralPath $Flag) {
    $result.action = 'skipped_pause'
    $result.summary = '已放置 watchdog_pause.flag，跳過自動恢復'
    if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }; exit 3
  }
  if (InMaint) {
    $result.action = 'skipped_maint'
    $result.summary = '維護時段 17:55–18:30，只檢測不動作：' + ($h1.issues -join ', ')
    if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }; exit 4
  }
  if ($h1.healthy) {
    $result.summary = $MsgOk
    if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }; exit 0
  }

  # 主人定案：四端都沒開 → 不冷啟動（維護可能故意關）
  if (Test-AllDown $h1.services) {
    $result.action = 'all_down'
    $result.summary = $MsgAllDown
    Log 'recover refused: all four down, will not start'
    if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }; exit 6
  }

  $issueKeys = @($h1.services.GetEnumerator() | Where-Object { $_.Value.status -ne 'ok' } | ForEach-Object { $_.Key })
  # Dual confirm: wait then re-check (soft only if map still looks ok or was soft)
  $includeSoft2 = $issueKeys -contains 'map'
  $confirmed = Confirm-Issues -issueKeys $issueKeys -IncludeSoft:$includeSoft2
  if ($confirmed.Count -eq 0) {
    $result.ok = $true
    $result.action = 'none'
    $result.summary = '第一次偵測到異常，但複檢已恢復正常，不重啟（避免誤殺）'
    $h3 = Get-Health
    $result.services = $h3.services
    if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }; exit 0
  }

  $hNow = Get-Health
  if ($confirmed -contains 'map' -and $hNow.services['map'].status -eq 'ok') {
    if (Test-MapSoftFrozen) { $hNow.services['map'].status = 'soft_freeze' }
  }
  # 複檢後若已變四端全沒開，同樣不冷啟動
  $stillAllDown = $true
  foreach ($key in @('login','char','map','web')) {
    $s = $hNow.services[$key]
    if ($s -and $s.status -ne 'down') { $stillAllDown = $false; break }
  }
  if ($stillAllDown) {
    $result.action = 'all_down'
    $result.services = $hNow.services
    $result.summary = $MsgAllDown
    Log 'recover refused after confirm: all four down'
    if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }; exit 6
  }

  $stRef = [ref]$st
  if (-not (CanRestart $stRef)) {
    $result.action = 'halted'
    $result.summary = ("{0} 分鐘內已自動恢復 {1} 次，已暫停。異常：{2}" -f $RestartWindowMin, $MaxRestarts, ($confirmed -join ','))
    PostDiscord $MsgHalt
    if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }; exit 5
  }

  $actions = New-Object System.Collections.Generic.List[string]
  PostDiscord $MsgRestart
  # Order: login -> char -> map -> web
  # 部分沒開（但非四端全沒）→ 補起；port_down／soft_freeze → 殺後重啟
  foreach ($key in @('login','char','map','web')) {
    if ($confirmed -notcontains $key) { continue }
    $svc = $Services | Where-Object { $_.Key -eq $key } | Select-Object -First 1
    $snap = $hNow.services[$key]
    if (-not $snap -or $snap.status -eq 'ok') { continue }
    if ($snap.status -eq 'down') {
      StartExe $svc
      $up = WaitUp $svc $WaitUpSec
      $tag = if ($up) { 'ok' } else { 'pending' }
      $actions.Add("$key`:started($tag)")
    } elseif ($snap.status -eq 'port_down' -or $snap.status -eq 'soft_freeze') {
      if ($key -eq 'map' -and $snap.status -eq 'soft_freeze') {
        $dumpPid = if ($snap.pid) { [int]$snap.pid } else { 0 }
        $dumpRes = $null
        try { $dumpRes = Dump-MapBeforeKill $dumpPid } catch { Log ("dump wrapper fail: {0}" -f $_.Exception.Message) }
        Apply-DumpToResult $result $dumpRes
      }
      KillExe $svc.Exe
      StartExe $svc
      $up = WaitUp $svc $WaitUpSec
      $tag = if ($up) { 'ok' } else { 'pending' }
      $actions.Add("$key`:restarted($tag)")
    }
  }

  RegisterRestart $stRef
  $hFinal = Get-Health
  $result.services = $hFinal.services
  $result.actions_taken = @($actions)
  $result.ok = $hFinal.healthy
  $result.action = $(if ($hFinal.healthy) { 'recovered' } else { 'partial' })
  $dumpHint = if ($result.dump_path) { ' dump=' + $result.dump_path } elseif ($null -ne $result.dump_ok -and -not $result.dump_ok) { ' dump=FAIL' } else { '' }
  $result.summary = $MsgRestart + $dumpHint + '：' + ($actions -join ', ') + '；現況健康=' + $hFinal.healthy
  Log $result.summary
  if ($Json) { $result | ConvertTo-Json -Depth 6 -Compress }
  else { Write-Output $result.summary }
  exit $(if ($hFinal.healthy) { 0 } else { 1 })
}
catch {
  Log ("ERROR: {0}" -f $_.Exception.Message)
  $err = [ordered]@{
    ok = $false
    action = 'error'
    summary = $_.Exception.Message
    services = @{}
    actions_taken = @()
    note_roweb = 'ROWEB 不在此腳本管理範圍'
  }
  if ($Json) { $err | ConvertTo-Json -Depth 6 -Compress }
  else { Write-Output $err.summary }
  exit 9
}
finally {
  if ($mutex) { try { $mutex.ReleaseMutex() | Out-Null } catch {}; $mutex.Dispose() }
}
