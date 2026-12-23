#Requires -Version 5.1
<#
.SYNOPSIS
  Player log retention: dry-run / install EVENT / batch DELETE.

.DESCRIPTION
  Keep forever picklog/zenylog types: A,T,V,B,E,I
    A=admin @item, T=trade, V=vending, B=buying, E=mail, I=auction
  Other types older than -Days (default 3) may be deleted.
  Never touches: atcommandlog, gm_tool_log.

  Credentials from conf/inter_athena.conf log_db_* (password not printed).
  Test + prod share the same ragnarok DB.

.EXAMPLE
  .\tools\purge_player_logs_3d.ps1
  .\tools\purge_player_logs_3d.ps1 -ApplyEvents
  .\tools\purge_player_logs_3d.ps1 -ExecuteNow -ConfirmExecute
#>
[CmdletBinding()]
param(
  [int]$Days = 3,
  [switch]$ApplyEvents,
  [switch]$ExecuteNow,
  [switch]$ConfirmExecute,
  [int]$BatchSize = 200000,
  [int]$MaxBatches = 50
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
if (-not (Test-Path (Join-Path $Root 'conf\inter_athena.conf'))) {
  $Root = 'C:\Users\adi\Desktop\Pandas-1.2.4'
}

$MysqlExe = 'C:\xampp\mysql\bin\mysql.exe'
if (-not (Test-Path $MysqlExe)) { throw "mysql.exe not found: $MysqlExe" }

$ConfPath = Join-Path $Root 'conf\inter_athena.conf'
$SqlEventPath = Join-Path $Root 'sql-files\purge_logs_keep_gm_trade_3d.sql'
$ConfLines = Get-Content -Path $ConfPath

function Get-ConfValue([string]$key) {
  foreach ($line in $ConfLines) {
    if ($line -match ("^\s*" + [regex]::Escape($key) + "\s*:\s*(.+)\s*$")) {
      return $Matches[1].Trim()
    }
  }
  return $null
}

$DbUser = Get-ConfValue 'log_db_id'
$DbPass = Get-ConfValue 'log_db_pw'
$DbHost = Get-ConfValue 'log_db_ip'
$DbPort = Get-ConfValue 'log_db_port'
$DbName = Get-ConfValue 'log_db_db'
if (-not $DbUser -or -not $DbPass -or -not $DbName) {
  throw 'Cannot read log_db_id / log_db_pw / log_db_db from inter_athena.conf'
}
if (-not $DbHost) { $DbHost = '127.0.0.1' }
if (-not $DbPort) { $DbPort = '3306' }

$KeepTypesSql = "'A','T','V','B','E','I'"
$Cnf = Join-Path $env:TEMP ('ro_purge_logs_{0}.cnf' -f [guid]::NewGuid().ToString('N'))
@(
  '[client]'
  "user=$DbUser"
  "password=$DbPass"
  "host=$DbHost"
  "port=$DbPort"
  'default-character-set=utf8mb4'
) | Set-Content -Path $Cnf -Encoding ASCII

function Invoke-Mysql([string]$Sql) {
  $argList = @(
    "--defaults-extra-file=$Cnf"
    $DbName
    '-e'
    $Sql
  )
  & $MysqlExe @argList
  if ($LASTEXITCODE -ne 0) { throw "mysql failed (exit $LASTEXITCODE)" }
}

function Invoke-MysqlScalar([string]$Sql) {
  $argList = @(
    "--defaults-extra-file=$Cnf"
    $DbName
    '-N'
    '-e'
    $Sql
  )
  $out = & $MysqlExe @argList 2>&1
  if ($LASTEXITCODE -ne 0) { throw ($out | Out-String) }
  $line = ($out | Where-Object { $_ -is [string] -or $_.ToString() } | Select-Object -First 1)
  return ([string]$line).Trim()
}

try {
  Write-Host '=== log retention tool (default: dry-run) ===' -ForegroundColor Cyan
  Write-Host ("DB={0}@{1}:{2}/{3}  Days={4}  KeepTypes=A,T,V,B,E,I" -f $DbUser, $DbHost, $DbPort, $DbName, $Days)
  Write-Host 'NOTE: test server and prod share this database.' -ForegroundColor Yellow
  Write-Host ''

  # Avoid PowerShell parsing @@ as splat: build SQL in pieces
  $sqlSched = 'SELECT ' + '@@' + 'event_scheduler'
  $sched = Invoke-MysqlScalar $sqlSched
  Write-Host ("event_scheduler = {0}" -f $sched)

  Write-Host ''
  Write-Host '-- current purge EVENTs --'
  Invoke-Mysql "SHOW EVENTS WHERE Name LIKE 'ev_purge_%'"

  Write-Host ''
  Write-Host '-- table sizes --'
  $sqlSize = @"
SELECT TABLE_NAME, TABLE_ROWS, ROUND((DATA_LENGTH+INDEX_LENGTH)/1024/1024,2) AS MB
FROM information_schema.TABLES
WHERE TABLE_SCHEMA='$DbName'
  AND TABLE_NAME IN ('picklog','zenylog','atcommandlog','gm_tool_log','cashlog','loginlog')
ORDER BY TABLE_NAME
"@
  Invoke-Mysql $sqlSize

  Write-Host ''
  Write-Host ("-- picklog older than {0}d by type --" -f $Days)
  $sqlPickByType = @"
SELECT type, COUNT(*) AS cnt
FROM picklog
WHERE time < (NOW() - INTERVAL $Days DAY)
GROUP BY type
ORDER BY cnt DESC
"@
  Invoke-Mysql $sqlPickByType

  $pickPurge = Invoke-MysqlScalar @"
SELECT COUNT(*) FROM picklog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type NOT IN ($KeepTypesSql)
"@
  $pickKeep = Invoke-MysqlScalar @"
SELECT COUNT(*) FROM picklog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type IN ($KeepTypesSql)
"@

  Write-Host ''
  Write-Host ("-- zenylog older than {0}d by type --" -f $Days)
  $sqlZenyByType = @"
SELECT type, COUNT(*) AS cnt
FROM zenylog
WHERE time < (NOW() - INTERVAL $Days DAY)
GROUP BY type
ORDER BY cnt DESC
"@
  Invoke-Mysql $sqlZenyByType

  $zenyPurge = Invoke-MysqlScalar @"
SELECT COUNT(*) FROM zenylog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type NOT IN ($KeepTypesSql)
"@
  $zenyKeep = Invoke-MysqlScalar @"
SELECT COUNT(*) FROM zenylog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type IN ($KeepTypesSql)
"@

  Write-Host ''
  Write-Host '=== dry-run summary ===' -ForegroundColor Green
  Write-Host ("picklog DELETE candidates (non-keep, >{0}d): {1}" -f $Days, $pickPurge)
  Write-Host ("picklog KEEP rows (keep types, >{0}d): {1}" -f $Days, $pickKeep)
  Write-Host ("zenylog DELETE candidates (non-keep, >{0}d): {1}" -f $Days, $zenyPurge)
  Write-Host ("zenylog KEEP rows (keep types, >{0}d): {1}" -f $Days, $zenyKeep)
  Write-Host 'atcommandlog / gm_tool_log: never deleted by this script'

  if ($ApplyEvents) {
    if (-not (Test-Path $SqlEventPath)) { throw "SQL not found: $SqlEventPath" }
    Write-Host ''
    Write-Host '=== Apply EVENTs (replaces old 7-day full purge) ===' -ForegroundColor Yellow
    $src = ($SqlEventPath -replace '\\', '/')
    $argList = @(
      "--defaults-extra-file=$Cnf"
      $DbName
      '-e'
      "SOURCE $src"
    )
    & $MysqlExe @argList
    if ($LASTEXITCODE -ne 0) { throw 'Apply EVENT SQL failed' }
    Write-Host 'Done. Current EVENTs:'
    Invoke-Mysql "SHOW EVENTS WHERE Name LIKE 'ev_purge_%'"
  }

  if ($ExecuteNow) {
    if (-not $ConfirmExecute) {
      Write-Host ''
      Write-Host '-ExecuteNow without -ConfirmExecute: no DELETE.' -ForegroundColor Yellow
      Write-Host 'To delete: .\tools\purge_player_logs_3d.ps1 -ExecuteNow -ConfirmExecute'
    } else {
      Write-Host ''
      Write-Host '=== batch DELETE (ConfirmExecute) ===' -ForegroundColor Red
      $totalPick = [int64]0
      $totalZeny = [int64]0

      for ($i = 1; $i -le $MaxBatches; $i++) {
        $before = [int64](Invoke-MysqlScalar @"
SELECT COUNT(*) FROM picklog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type NOT IN ($KeepTypesSql)
"@)
        if ($before -le 0) { Write-Host 'picklog: nothing left to delete'; break }
        Invoke-Mysql @"
DELETE FROM picklog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type NOT IN ($KeepTypesSql)
LIMIT $BatchSize
"@
        $after = [int64](Invoke-MysqlScalar @"
SELECT COUNT(*) FROM picklog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type NOT IN ($KeepTypesSql)
"@)
        $deleted = $before - $after
        $totalPick += $deleted
        Write-Host ("picklog batch {0}: deleted={1} remain~={2}" -f $i, $deleted, $after)
        if ($deleted -le 0) { break }
      }

      for ($i = 1; $i -le $MaxBatches; $i++) {
        $before = [int64](Invoke-MysqlScalar @"
SELECT COUNT(*) FROM zenylog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type NOT IN ($KeepTypesSql)
"@)
        if ($before -le 0) { Write-Host 'zenylog: nothing left to delete'; break }
        Invoke-Mysql @"
DELETE FROM zenylog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type NOT IN ($KeepTypesSql)
LIMIT $BatchSize
"@
        $after = [int64](Invoke-MysqlScalar @"
SELECT COUNT(*) FROM zenylog
WHERE time < (NOW() - INTERVAL $Days DAY)
  AND type NOT IN ($KeepTypesSql)
"@)
        $deleted = $before - $after
        $totalZeny += $deleted
        Write-Host ("zenylog batch {0}: deleted={1} remain~={2}" -f $i, $deleted, $after)
        if ($deleted -le 0) { break }
      }

      Write-Host ("total deleted picklog={0} zenylog={1}" -f $totalPick, $totalZeny) -ForegroundColor Green
      Write-Host 'Tip: off-peak OPTIMIZE TABLE picklog, zenylog;'
    }
  }

  if (-not $ApplyEvents -and -not $ExecuteNow) {
    Write-Host ''
    Write-Host 'Next (after owner approval):' -ForegroundColor Cyan
    Write-Host '  1) Install schedule: .\tools\purge_player_logs_3d.ps1 -ApplyEvents'
    Write-Host '  2) Catch up now:     .\tools\purge_player_logs_3d.ps1 -ExecuteNow -ConfirmExecute'
    Write-Host 'See: 日誌保留策略.md'
  }
}
finally {
  Remove-Item -Path $Cnf -Force -ErrorAction SilentlyContinue
}
