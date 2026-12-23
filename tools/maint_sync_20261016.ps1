# UTF-8 with BOM — FreeRO 2026-10-16 20:00 full maintenance
# Fixed 2026-10-16 ~18:08: previous file was corrupted (Patch-ScriptsCustom splice broke parse)
$ErrorActionPreference = 'Continue'
$TestRoot = 'C:\Users\adi\Desktop\Pandas-1.2.4'
$ProdRoot = 'C:\Users\adi\Desktop\開服'
$Roweb = 'C:\Users\adi\Desktop\ROWEB'
$BakRoot = Join-Path $ProdRoot 'backup\maint_20261016_2000'
$Log = Join-Path $BakRoot 'maint.log'
$FlagDone = Join-Path $BakRoot 'DONE.flag'
$FlagClient = Join-Path $BakRoot 'CLIENT_PUBLISHED.flag'
$ConsoleSrc = Join-Path $TestRoot 'tools\console_reload.py'
$DbPy = Join-Path $TestRoot 'tools\db.py'
$Lock = Join-Path $BakRoot 'maint.lock'

function Log([string]$m) {
  if (-not (Test-Path -LiteralPath $BakRoot)) { New-Item -ItemType Directory -Path $BakRoot -Force | Out-Null }
  $line = ('[{0}] {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $m)
  Add-Content -LiteralPath $Log -Value $line -Encoding UTF8
  Write-Output $line
}

function Get-Md5([string]$path) {
  if (-not (Test-Path -LiteralPath $path)) { return $null }
  return (Get-FileHash -LiteralPath $path -Algorithm MD5).Hash
}

function Backup-ThenCopy([string]$rel) {
  $src = Join-Path $TestRoot $rel
  $dst = Join-Path $ProdRoot $rel
  if (-not (Test-Path -LiteralPath $src)) { Log ("MISS_SRC $rel"); return $false }
  $bak = Join-Path $BakRoot $rel
  $bakDir = Split-Path -Parent $bak
  if (-not (Test-Path -LiteralPath $bakDir)) { New-Item -ItemType Directory -Path $bakDir -Force | Out-Null }
  if (Test-Path -LiteralPath $dst) {
    [IO.File]::WriteAllBytes($bak, [IO.File]::ReadAllBytes($dst))
  }
  $dstDir = Split-Path -Parent $dst
  if (-not (Test-Path -LiteralPath $dstDir)) { New-Item -ItemType Directory -Path $dstDir -Force | Out-Null }
  $old = Get-Md5 $dst
  [IO.File]::WriteAllBytes($dst, [IO.File]::ReadAllBytes($src))
  $new = Get-Md5 $dst
  $want = Get-Md5 $src
  if ($new -ne $want) { Log ("FAIL_MD5 $rel got=$new want=$want"); return $false }
  Log ("SYNC $rel old=$old new=$new")
  return $true
}

function Get-ProdProcs([string]$name) {
  $list = @()
  foreach ($p in (Get-CimInstance Win32_Process -Filter ("Name='{0}'" -f $name))) {
    if ($p.ExecutablePath -and $p.ExecutablePath.StartsWith($ProdRoot, [StringComparison]::OrdinalIgnoreCase)) {
      $list += $p
    }
  }
  return $list
}

function Send-Console([int]$mapPid, [string]$cmd, [int]$waitSec=3) {
  $dst = Join-Path $env:TEMP ('console_reload_m_{0}.py' -f $PID)
  $out = Join-Path $env:TEMP ('maint_con_{0}.txt' -f (Get-Date -Format 'HHmmssfff'))
  Copy-Item -LiteralPath $ConsoleSrc -Destination $dst -Force
  python $dst $mapPid $cmd $out $waitSec | Out-Null
  $t = ''
  if (Test-Path -LiteralPath $out) { $t = Get-Content -LiteralPath $out -Raw -Encoding UTF8 }
  Remove-Item $dst,$out -Force -ErrorAction SilentlyContinue
  if ($t -match 'ABORT') { Log "ABORT console busy for: $cmd"; return $false }
  Log ("console: $cmd")
  return $true
}

function Stop-ProdServers {
  $maps = @(Get-ProdProcs 'map-server.exe')
  if ($maps.Count -gt 0) {
    $mapPid = [int]$maps[0].ProcessId
    Log "final broadcast + kickall + shutdown mapPid=$mapPid"
    Send-Console $mapPid 'admin:@kami 【維護開始】伺服器現在開始維護，即將關服。預計約 30～45 分鐘後開服；開服後請執行更新器再登入。感謝配合！' 2 | Out-Null
    Start-Sleep -Seconds 2
    Send-Console $mapPid 'admin:@kickall' 3 | Out-Null
    Start-Sleep -Seconds 8
    Send-Console $mapPid 'server:shutdown' 5 | Out-Null
    Start-Sleep -Seconds 10
  }
  foreach ($name in @('map-server.exe','char-server.exe','login-server.exe','web-server.exe')) {
    foreach ($p in @(Get-ProdProcs $name)) {
      Log ("stop {0} pid={1}" -f $name, $p.ProcessId)
      try { Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop } catch { Log ("warn stop $($p.ProcessId): $_") }
    }
  }
  for ($i=0; $i -lt 30; $i++) {
    $busy = @(Get-NetTCPConnection -LocalPort 6900,6121,5121,3000 -State Listen -ErrorAction SilentlyContinue)
    if ($busy.Count -eq 0) { Log 'ports free'; return }
    Start-Sleep -Seconds 2
  }
  Log 'WARN ports still busy'
}

function Stop-Roweb {
  Log 'stop ROWEB'
  cmd /c "`"$Roweb\停止.bat`" silent"
  Start-Sleep -Seconds 3
}

function Start-ProdServers {
  $order = @('login-server.exe','char-server.exe','web-server.exe','map-server.exe')
  foreach ($exe in $order) {
    $title = $exe -replace '-server\.exe',''
    $cmdLine = 'cmd.exe /k "title FreeRO-' + $title + ' && cd /d ' + $ProdRoot + ' && ' + $exe + '"'
    $startup = New-CimInstance -CimClassName Win32_ProcessStartup -Namespace root/cimv2 -ClientOnly
    $startup.ShowWindow = 1
    $r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
      CommandLine = $cmdLine
      CurrentDirectory = $ProdRoot
      ProcessStartupInformation = $startup
    }
    Log ("start $exe ReturnValue=$($r.ReturnValue) Pid=$($r.ProcessId)")
    Start-Sleep -Seconds 8
  }
}

function Start-Roweb {
  Log 'start ROWEB'
  Start-Process -FilePath (Join-Path $Roweb '啟動.bat') -WorkingDirectory $Roweb
}

function Patch-ScriptsCustom {
  $rel = 'npc\scripts_custom.conf'
  $dst = Join-Path $ProdRoot $rel
  $bak = Join-Path $BakRoot $rel
  $bakDir = Split-Path -Parent $bak
  if (-not (Test-Path -LiteralPath $bakDir)) { New-Item -ItemType Directory -Path $bakDir -Force | Out-Null }
  [IO.File]::WriteAllBytes($bak, [IO.File]::ReadAllBytes($dst))
  $enc = New-Object System.Text.UTF8Encoding $false
  $list = New-Object System.Collections.Generic.List[string]
  foreach ($ln in ($enc.GetString([IO.File]::ReadAllBytes($dst)) -split "`r`n", -1)) { [void]$list.Add($ln) }

  for ($i=0; $i -lt $list.Count; $i++) {
    if ($list[$i] -match '^\s*npc:\s*npc/custom/極速快感\.txt\s*$') {
      $list[$i] = '//npc: npc/custom/極速快感.txt'
      Log "conf: comment 極速快感 line $($i+1)"
    }
  }

  $need = @(
    'npc/custom/快感.txt',
    'npc/custom/每週世界首領.txt',
    'npc/custom/每週爬塔.txt',
    'npc/custom/怪物圖鑑.txt',
    'npc/custom/打洞師.txt',
    'npc/custom/套裝拆解員.txt',
    'npc/custom/強化裝備附魔.txt'
  )
  foreach ($marker in $need) {
    $found = $false
    for ($i=0; $i -lt $list.Count; $i++) {
      if ($list[$i] -match ('npc:\s*' + [regex]::Escape($marker) + '\s*$')) {
        $found = $true
        if ($list[$i] -match '^\s*//') {
          $list[$i] = 'npc: ' + $marker
          Log "conf: uncomment $marker"
        }
      }
    }
    if (-not $found) {
      [void]$list.Add('')
      [void]$list.Add(('// -- auto 2026-10-16 ' + $marker))
      [void]$list.Add(('npc: ' + $marker))
      Log "conf: append $marker"
    }
  }

  $out = [string]::Join("`r`n", $list.ToArray())
  if (-not $out.EndsWith("`r`n")) { $out += "`r`n" }
  [IO.File]::WriteAllBytes($dst, $enc.GetBytes($out))
  $check = $enc.GetString([IO.File]::ReadAllBytes($dst))
  if ($check -match '(?m)^\s*npc:\s*npc/custom/測服標記\.txt') { throw 'FORBIDDEN 測服標記 enabled' }
  if ($check -match '(?m)^\s*npc:\s*npc/custom/天賦_臨時URL測試\.txt') { throw 'FORBIDDEN 天賦_臨時URL測試 enabled' }
  Log 'scripts_custom.conf surgical patch done'
}

function Import-SqlIfNeeded {
  $sqls = @(
    @{name='weekly_tower'; file=(Join-Path $TestRoot 'sql-files\weekly_tower.sql'); table='weekly_tower_rank'},
    @{name='worldboss_event'; file=(Join-Path $TestRoot 'sql-files\worldboss_event.sql'); table='worldboss_event'}
  )
  foreach ($s in $sqls) {
    if (-not (Test-Path -LiteralPath $s.file)) { Log ("MISS_SQL $($s.file)"); continue }
    $q = "SELECT COUNT(*) c FROM information_schema.tables WHERE table_schema='ragnarok' AND table_name='$($s.table)'"
    $out = & python $DbPy $q 2>&1 | Out-String
    Log ("SQL check $($s.table): $out")
    if ($out -match '(?m)^\s*0\s*$') {
      $sqlBak = Join-Path $BakRoot ("sql_before_$($s.name).txt")
      & python $DbPy "SHOW TABLES LIKE '%$($s.name)%'" 2>&1 | Set-Content -LiteralPath $sqlBak -Encoding UTF8
      Log "IMPORT $($s.file)"
      & python $DbPy $s.file 2>&1 | Tee-Object -Variable imp | Out-Null
      Log ("IMPORT_RESULT $($s.name): $imp")
    } else {
      Log "SKIP import $($s.name) (table exists or uncertain)"
    }
  }
}

function Restart-DcBot {
  $botDir = 'C:\Users\adi\Desktop\dc機器人'
  $nodes = Get-CimInstance Win32_Process -Filter "Name='node.exe'" | Where-Object {
    $_.CommandLine -and ($_.CommandLine -like '*dc機器人*bot.js*' -or $_.CommandLine -like '*dc*\bot.js*')
  }
  foreach ($n in $nodes) {
    Log "stop dc bot pid=$($n.ProcessId)"
    Stop-Process -Id $n.ProcessId -Force -ErrorAction SilentlyContinue
  }
  Start-Sleep -Seconds 2
  if (Test-Path -LiteralPath (Join-Path $botDir 'start_bot.bat')) {
    Start-Process -FilePath (Join-Path $botDir 'start_bot.bat') -WorkingDirectory $botDir
    Log 'started dc bot via start_bot.bat'
  } elseif (Test-Path -LiteralPath (Join-Path $botDir 'start.bat')) {
    Start-Process -FilePath (Join-Path $botDir 'start.bat') -WorkingDirectory $botDir
    Log 'started dc bot via start.bat'
  } else {
    Log 'WARN no dc bot start bat'
  }
}

function Test-ProdServersHealthy {
  $issues = New-Object System.Collections.Generic.List[string]
  foreach ($name in @('login-server.exe','char-server.exe','map-server.exe','web-server.exe')) {
    $procs = @(Get-ProdProcs $name)
    if ($procs.Count -eq 0) {
      [void]$issues.Add("PROC_MISSING $name")
    } else {
      Log ("OK proc $name pid=$($procs[0].ProcessId)")
    }
  }
  $needPorts = @(6900, 6121, 5121, 3000, 3338)
  $optPorts = @(5173)
  $listening = @{}
  foreach ($c in @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue)) {
    $listening[[int]$c.LocalPort] = $true
  }
  foreach ($port in $needPorts) {
    if ($listening.ContainsKey($port)) {
      Log "OK port $port LISTEN"
    } else {
      [void]$issues.Add("PORT_MISSING $port")
    }
  }
  foreach ($port in $optPorts) {
    if ($listening.ContainsKey($port)) { Log "OK port $port LISTEN (optional)" }
    else { Log "WARN port $port not LISTEN (optional ROWEB Vite)" }
  }
  return ,$issues.ToArray()
}

function Assert-ServersUp {
  $flagOk = Join-Path $BakRoot 'SERVERS_OK.flag'
  $flagFail = Join-Path $BakRoot 'SERVERS_FAIL.flag'
  Remove-Item -LiteralPath $flagOk,$flagFail -Force -ErrorAction SilentlyContinue

  Log '==== SERVER HEALTH CHECK (wait 25s) ===='
  Start-Sleep -Seconds 25
  $issues = @(Test-ProdServersHealthy)
  if ($issues.Count -gt 0) {
    Log ('HEALTH_FAIL first: ' + ($issues -join '; '))
    Log '==== RETRY start prod + ROWEB once ===='
    Start-ProdServers
    Start-Sleep -Seconds 10
    Start-Roweb
    Start-Sleep -Seconds 25
    $issues = @(Test-ProdServersHealthy)
  }

  if ($issues.Count -gt 0) {
    $msg = ($issues -join '; ')
    'fail' | Set-Content -LiteralPath $flagFail -Encoding ASCII
    Log '!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!'
    Log ('!!! SERVERS_FAIL: ' + $msg)
    Log '!!! 正式四端／埠未就緒，請主人立刻人工檢查開服目錄進程與埠 !!!'
    Log '!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!'
    Write-Host ''
    Write-Host '!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!' -ForegroundColor Red
    Write-Host ('!!! SERVERS_FAIL: ' + $msg) -ForegroundColor Red
    Write-Host '!!! Prod servers/ports NOT ready — check 開服 NOW !!!' -ForegroundColor Red
    Write-Host '!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!!' -ForegroundColor Red
    throw ("SERVERS_FAIL: $msg")
  }

  'ok' | Set-Content -LiteralPath $flagOk -Encoding ASCII
  Log '==== SERVERS_OK (procs + ports) ===='
}

# ---- main ----
if (Test-Path -LiteralPath $FlagDone) { Log 'DONE.flag exists, exit'; exit 0 }
if (Test-Path -LiteralPath $Lock) {
  $age = (Get-Date) - (Get-Item -LiteralPath $Lock).LastWriteTime
  if ($age.TotalMinutes -lt 90) { Log 'lock present, exit'; exit 1 }
}
if (-not (Test-Path -LiteralPath $BakRoot)) { New-Item -ItemType Directory -Path $BakRoot -Force | Out-Null }
'running' | Set-Content -LiteralPath $Lock -Encoding ASCII
Log '==== MAINT START ===='
$clientOk = Test-Path -LiteralPath $FlagClient
if (-not $clientOk) {
  $pv = (Get-Content 'C:\xampp\htdocs\patch\version.txt' -Raw).Trim()
  $wv = (Get-Content 'C:\xampp\htdocs\webdata\version.txt' -Raw).Trim()
  if ([int]$pv -ge 158 -and [int]$wv -ge 138) { $clientOk = $true; Log "client versions ok patch=$pv web=$wv" }
  else { Log "WARN client may not published patch=$pv web=$wv" }
} else {
  Log 'CLIENT_PUBLISHED.flag present'
}

try {
  Stop-Roweb
  Stop-ProdServers

  foreach ($exe in @('map-server.exe','login-server.exe','char-server.exe','web-server.exe')) {
    $s = Join-Path $TestRoot $exe
    $d = Join-Path $ProdRoot $exe
    $sm = Get-Md5 $s; $dm = Get-Md5 $d
    if ($sm -and $dm -and $sm -ne $dm) {
      $bak = Join-Path $BakRoot $exe
      [IO.File]::WriteAllBytes($bak, [IO.File]::ReadAllBytes($d))
      $tmp = $d + '.new'
      [IO.File]::WriteAllBytes($tmp, [IO.File]::ReadAllBytes($s))
      if ((Get-Md5 $tmp) -ne $sm) { throw "exe md5 fail $exe" }
      if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Force }
      Rename-Item -LiteralPath $tmp -NewName $exe
      Log "EXE $exe $dm -> $sm"
    } else {
      Log "EXE skip $exe (same or missing) test=$sm prod=$dm"
    }
  }

  # Never touch conf/import
  $yml = @(
    'db\import\item_db.yml',
    'db\import\skill_db.yml',
    'db\import\mob_db.yml',
    'db\import\mob_avail.yml',
    'db\import\mob_skill_db.txt',
    'db\import\instance_db.yml',
    'db\import\achievement_db.yml'
  )
  foreach ($r in $yml) { Backup-ThenCopy $r | Out-Null }

  $npcs = @(
    'npc\custom\快感.txt',
    'npc\custom\打洞師.txt',
    'npc\custom\每週爬塔.txt',
    'npc\custom\每週世界首領.txt',
    'npc\custom\怪物圖鑑.txt',
    'npc\custom\套裝拆解員.txt',
    'npc\custom\裝備附魔師.txt',
    'npc\custom\強化裝備附魔.txt',
    'npc\custom\召喚術.txt',
    'npc\custom\攻城掠地.txt',
    'npc\custom\autofarm_quest_board.txt',
    'npc\custom\更新告示.txt',
    'npc\custom\活動_NPC入口.txt',
    'npc\custom\綿綿島肉鴿.txt',
    'npc\merchants\refine.txt',
    'npc\scripts_athena.conf',
    'npc\re\scripts_athena.conf',
    'npc\pre-re\scripts_athena.conf'
  )
  foreach ($r in $npcs) {
    if (Test-Path -LiteralPath (Join-Path $TestRoot $r)) { Backup-ThenCopy $r | Out-Null }
    else { Log "skip missing $r" }
  }

  Patch-ScriptsCustom
  Import-SqlIfNeeded

  foreach ($r in @('map-server.exe','db\import\item_db.yml','db\import\skill_db.yml','npc\custom\裝備附魔師.txt','npc\custom\強化裝備附魔.txt','npc\custom\快感.txt')) {
    $a = Get-Md5 (Join-Path $TestRoot $r)
    $b = Get-Md5 (Join-Path $ProdRoot $r)
    Log "VERIFY $r test=$a prod=$b match=$($a -eq $b)"
  }

  Start-ProdServers
  Start-Sleep -Seconds 25
  Start-Roweb
  Restart-DcBot
  Assert-ServersUp

  'ok' | Set-Content -LiteralPath $FlagDone -Encoding ASCII
  Log '==== MAINT DONE ===='
} catch {
  Log ("FATAL: " + $_.Exception.Message)
  Log $_.ScriptStackTrace
  exit 2
} finally {
  Remove-Item -LiteralPath $Lock -Force -ErrorAction SilentlyContinue
}