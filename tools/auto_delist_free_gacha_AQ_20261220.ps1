# 2026-12-20 00:00 auto-delist Free Gacha A-Q from cash shop (New + Consumables)
# Triggered by Scheduled Task: FreeRO_Delist_FreeGachaAQ_20261220
# Removes # BEGIN_FREE_GACHA_AQ_20261220 ... # END_FREE_GACHA_AQ_20261220 blocks, then reloaditemdb.
$ErrorActionPreference = 'Stop'
$logDir = 'C:\Users\adi\Desktop\Pandas-1.2.4\logs'
if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir | Out-Null }
$log = Join-Path $logDir ("auto_delist_free_gacha_AQ_{0:yyyyMMdd_HHmmss}.log" -f (Get-Date))
function Log([string]$m) {
    $line = '{0:yyyy-MM-dd HH:mm:ss} {1}' -f (Get-Date), $m
    Add-Content -LiteralPath $log -Value $line -Encoding UTF8
    Write-Output $line
}

Log 'START Free Gacha A-Q delist'

$targets = @(
    'C:\Users\adi\Desktop\Pandas-1.2.4\db\import\item_cash.yml',
    'C:\Users\adi\Desktop\Pandas-1.2.4\db\import-tmpl\item_cash.yml',
    'C:\Users\adi\Desktop\開服\db\import\item_cash.yml'
)
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$changed = 0
foreach ($p in $targets) {
    if (-not (Test-Path -LiteralPath $p)) {
        Log "SKIP missing: $p"
        continue
    }
    $txt = [System.IO.File]::ReadAllText($p, $utf8NoBom)
    if ($txt -notmatch 'BEGIN_FREE_GACHA_AQ_20261220') {
        Log "SKIP no marker (already delisted?): $p"
        continue
    }
    $bak = "$p.bak_auto_delist_AQ_$((Get-Date).ToString('yyyyMMdd_HHmmss'))"
    [System.IO.File]::Copy($p, $bak, $true)
    $newTxt = [regex]::Replace($txt, '(?ms)[ \t]*# BEGIN_FREE_GACHA_AQ_20261220.*?# END_FREE_GACHA_AQ_20261220\r?\n', '')
    if ($newTxt -eq $txt) {
        Log "WARN regex no change: $p"
        continue
    }
    if ($newTxt -match 'Item: Free_Gacha_[A-Q]\b') {
        Log "ABORT still has Free_Gacha after strip: $p"
        throw "Strip incomplete for $p"
    }
    [System.IO.File]::WriteAllText($p, $newTxt, $utf8NoBom)
    $changed++
    Log ("OK stripped MD5={0} bak={1} path={2}" -f (Get-FileHash -LiteralPath $p -Algorithm MD5).Hash, $bak, $p)
}

if ($changed -eq 0) {
    Log 'No yml changed; skip reload'
    Log 'END'
    exit 0
}

function Invoke-MapReload([string]$pathLike, [string]$label) {
    $proc = Get-CimInstance Win32_Process -Filter "Name='map-server.exe'" |
        Where-Object { $_.ExecutablePath -like $pathLike } |
        Select-Object -First 1
    if (-not $proc) {
        Log "No map-server for $label ($pathLike); yml on disk only"
        return
    }
    $mapPid = $proc.ProcessId
    Log "map $label PID=$mapPid"
    $tmp = Join-Path $env:TEMP ("console_reload_delist_AQ_{0}.py" -f $label)
    Copy-Item 'C:\Users\adi\Desktop\Pandas-1.2.4\tools\console_reload.py' $tmp -Force
    $out = Join-Path $env:TEMP ("delist_AQ_reload_{0}.txt" -f $label)
    try {
        # announce -> wait 5s -> reload (reload-announce-wait)
        python $tmp $mapPid 'admin:@kami 【系統】商城即將下架自由轉蛋 A～Q，約 5 秒後生效，請稍候。' $out 3
        Start-Sleep -Seconds 5
        python $tmp $mapPid 'admin:@reloaditemdb' $out 25
        python $tmp $mapPid 'admin:@kami 【系統公告】商城「自由轉蛋 A～Q」販售時間已結束，已自動下架。' $out 3
        Log "reload done for $label; out=$out"
    }
    finally {
        Remove-Item $tmp -ErrorAction SilentlyContinue
    }
}

Invoke-MapReload '*\開服\*' 'prod'
Invoke-MapReload '*\Pandas-1.2.4\*' 'test'
Log 'END'
