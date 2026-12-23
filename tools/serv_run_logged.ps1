# 執行 rAthena 伺服器 exe，同時輸出到 CMD 視窗與 log 檔（供控制器外部 attach 讀取）
# 必須在 Start 後立刻 BeginOutputReadLine／BeginErrorReadLine，避免 pipe 塞滿導致 map 開機卡死。
param(
    [Parameter(Mandatory = $true)][string]$ExeName,
    [Parameter(Mandatory = $true)][string]$OutLog,
    [string]$ErrLog = ""
)

$ErrorActionPreference = 'Continue'
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $root

$enc = [System.Text.Encoding]::GetEncoding(950)
$exe = Join-Path $root $ExeName
$outPath = Join-Path $root $OutLog
$errPath = if ($ErrLog) { Join-Path $root $ErrLog } else { $outPath }

foreach ($path in @($outPath, $errPath)) {
    $dir = Split-Path $path -Parent
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}

$stamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
[System.IO.File]::AppendAllText($outPath, "`r`n===== $stamp $ExeName =====`r`n", $enc)

$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = $exe
$psi.WorkingDirectory = $root
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$psi.StandardOutputEncoding = $enc
$psi.StandardErrorEncoding = $enc

$proc = New-Object System.Diagnostics.Process
$proc.StartInfo = $psi

# 同步佇列：事件執行緒只 enqueue，主執行緒寫檔／顯示（避免 PS runspace 問題）
$queue = [System.Collections.Concurrent.ConcurrentQueue[string]]::new()
$outEv = [System.Diagnostics.DataReceivedEventHandler]{
    if ($null -ne $EventArgs.Data) { [void]$queue.Enqueue('O|' + $EventArgs.Data) }
}
$errEv = [System.Diagnostics.DataReceivedEventHandler]{
    if ($null -ne $EventArgs.Data) { [void]$queue.Enqueue('E|' + $EventArgs.Data) }
}
$proc.add_OutputDataReceived($outEv)
$proc.add_ErrorDataReceived($errEv)

[void]$proc.Start()
$proc.BeginOutputReadLine()
$proc.BeginErrorReadLine()

while (-not $proc.HasExited) {
    $line = $null
    while ($queue.TryDequeue([ref]$line)) {
        $kind = $line.Substring(0, 1)
        $text = $line.Substring(2)
        if ($kind -eq 'E') { Write-Host $text -ForegroundColor Yellow }
        else { Write-Host $text }
        $dest = if ($kind -eq 'E') { $errPath } else { $outPath }
        [System.IO.File]::AppendAllText($dest, $text + "`r`n", $enc)
    }
    Start-Sleep -Milliseconds 50
}
# drain remaining
$line = $null
while ($queue.TryDequeue([ref]$line)) {
    $kind = $line.Substring(0, 1)
    $text = $line.Substring(2)
    if ($kind -eq 'E') { Write-Host $text -ForegroundColor Yellow }
    else { Write-Host $text }
    $dest = if ($kind -eq 'E') { $errPath } else { $outPath }
    [System.IO.File]::AppendAllText($dest, $text + "`r`n", $enc)
}

exit $proc.ExitCode
