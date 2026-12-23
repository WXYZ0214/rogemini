# UTF-8 with BOM required (PS 5.1)
# FreeRO maintenance announce loop 2026-10-16
$ErrorActionPreference = 'Continue'
$LogDir = 'C:\Users\adi\Desktop\開服\backup\maint_20261016_2000'
$Log = Join-Path $LogDir 'announce.log'
$State = Join-Path $LogDir 'announce_state.json'
$ConsoleSrc = 'C:\Users\adi\Desktop\Pandas-1.2.4\tools\console_reload.py'
$ProdMapPath = 'C:\Users\adi\Desktop\開服\map-server.exe'
$MaintEnd = Get-Date '2026-10-16 20:00:00'

function Log([string]$m) {
  $line = ('[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m)
  Add-Content -LiteralPath $Log -Value $line -Encoding UTF8
  Write-Output $line
}

function Get-ProdMapPid {
  $procs = Get-CimInstance Win32_Process -Filter "Name='map-server.exe'"
  foreach ($p in $procs) {
    if ($p.ExecutablePath -and ($p.ExecutablePath -ieq $ProdMapPath)) { return [int]$p.ProcessId }
  }
  return $null
}

function Send-Kami([string]$body) {
  $mapPid = Get-ProdMapPid
  if (-not $mapPid) { Log 'SKIP: no prod map-server'; return $false }
  $dst = Join-Path $env:TEMP ('console_reload_ann_{0}.py' -f $PID)
  $out = Join-Path $env:TEMP ('ann_out_{0}.txt' -f (Get-Date -Format 'HHmmss'))
  Copy-Item -LiteralPath $ConsoleSrc -Destination $dst -Force
  $cmd = 'admin:@kami ' + $body
  $cp950 = [Text.Encoding]::GetEncoding(950)
  $blen = $cp950.GetByteCount($body)
  if ($blen -gt 240) { Log ("WARN CP950 bytes=$blen may truncate") }
  python $dst $mapPid $cmd $out 2 | Out-Null
  $ok = $false
  if (Test-Path -LiteralPath $out) {
    $t = Get-Content -LiteralPath $out -Raw -Encoding UTF8
    if ($t -match 'written=\d+/\d+' -and $t -notmatch 'ABORT') { $ok = $true }
    Log ("send mapPid=$mapPid ok=$ok bytes=$blen")
  } else { Log 'FAIL: no out file' }
  Remove-Item $dst,$out -Force -ErrorAction SilentlyContinue
  return $ok
}

function Get-Slots {
  $slots = New-Object System.Collections.Generic.List[datetime]
  $t = Get-Date '2026-10-16 14:00:00'
  while ($t -lt (Get-Date '2026-10-16 19:00:00')) { [void]$slots.Add($t); $t = $t.AddMinutes(30) }
  $t = Get-Date '2026-10-16 19:00:00'
  while ($t -le (Get-Date '2026-10-16 19:50:00')) { [void]$slots.Add($t); $t = $t.AddMinutes(10) }
  [void]$slots.Add((Get-Date '2026-10-16 19:57:00'))
  [void]$slots.Add((Get-Date '2026-10-16 19:58:00'))
  [void]$slots.Add((Get-Date '2026-10-16 19:59:00'))
  return $slots
}

function MsgFor([datetime]$when) {
  $left = [math]::Max(0, [int](($MaintEnd - $when).TotalMinutes))
  if ($when -ge (Get-Date '2026-10-16 19:57:00')) {
    return ("【維護倒數】還有約 {0} 分鐘，今晚 20:00 開始維護（約 30～45 分鐘）。請立刻找安全地點下線；維護後請執行更新器再登入。" -f $left)
  }
  if ($when -ge (Get-Date '2026-10-16 19:00:00')) {
    return ("【維護預告】今晚 20:00 維護，約還有 {0} 分鐘。內容含新技能、附魔強化、活動與系統更新。請提前下線；維護後請執行更新器（桌面／網頁）。" -f $left)
  }
  return '【維護預告】今晚 20:00（台北）伺服器維護，預計約 30～45 分鐘。內容含新技能、附魔強化、活動與系統更新。請提前找安全地點下線；維護後請執行更新器再登入。'
}

if (-not (Test-Path -LiteralPath $LogDir)) { New-Item -ItemType Directory -Path $LogDir -Force | Out-Null }
Log 'announce loop start'
$done = @{}
if (Test-Path -LiteralPath $State) {
  try {
    $obj = Get-Content -LiteralPath $State -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($obj) {
      foreach ($prop in $obj.PSObject.Properties) { $done[$prop.Name] = [string]$prop.Value }
    }
  } catch { $done = @{} }
}

$slots = Get-Slots
foreach ($slot in $slots) {
  $key = $slot.ToString('yyyy-MM-dd HH:mm')
  if ($done.ContainsKey($key) -and $done[$key] -eq 'ok') { continue }
  $now = Get-Date
  if ($now -gt $MaintEnd) { Log 'past 20:00, exit'; break }
  if ($slot -gt $now) {
    $wait = [int](($slot - $now).TotalSeconds) + 1
    Log ("sleep until $key ($wait sec)")
    Start-Sleep -Seconds $wait
  }
  if ((Get-Date) -gt $slot.AddMinutes(2) -and $slot -lt (Get-Date '2026-10-16 19:57:00')) {
    Log ("SKIP late $key"); $done[$key] = 'late'
  } else {
    $msg = MsgFor $slot
    $ok = Send-Kami $msg
    if ($ok) { $done[$key] = 'ok' } else { $done[$key] = 'fail' }
  }
  ($done | ConvertTo-Json) | Set-Content -LiteralPath $State -Encoding UTF8
}
Log 'announce loop end'
