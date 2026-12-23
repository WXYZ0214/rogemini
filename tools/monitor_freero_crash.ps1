# FreeRO freero.exe crash monitor (local client) - UTF-8 BOM required for PS 5.1
param(
    [string]$GameRoot = 'C:\Users\adi\Desktop\自由仙境',
    [int]$PollSec = 2,
    [int]$HeartbeatSec = 120,
    [switch]$NoHeartbeat,
    [switch]$UseMiniDump
)

$ErrorActionPreference = 'Continue'
$Host.UI.RawUI.WindowTitle = 'FreeRO freero crash monitor'

$FreeroExe = Join-Path $GameRoot 'freero.exe'
$FreeroUiDll = Join-Path $GameRoot 'FreeRO_UI.dll'
$FreeroUiLog = Join-Path $GameRoot 'FreeRO_UI.log'
$ReportBase = Join-Path $GameRoot 'crash_reports'
$MonitorLog = Join-Path $ReportBase 'monitor.log'
$DumpFolder = Join-Path $env:LOCALAPPDATA 'CrashDumps'
$LocalDumpsKey = 'HKCU:\Software\Microsoft\Windows\Windows Error Reporting\LocalDumps\freero.exe'

# Get-Process.Path / MainModule is often empty under nProtect. PROCESS_QUERY_LIMITED_INFORMATION still works.
if (-not ('FreeRoCrashMon.ImagePath' -as [type])) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Text;
namespace FreeRoCrashMon {
    public static class ImagePath {
        [DllImport("kernel32.dll", SetLastError=true)]
        static extern IntPtr OpenProcess(uint access, bool inherit, int pid);
        [DllImport("kernel32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
        static extern bool QueryFullProcessImageName(IntPtr h, int flags, StringBuilder buf, ref int size);
        [DllImport("kernel32.dll")]
        static extern bool CloseHandle(IntPtr h);
        public static string Query(int pid) {
            IntPtr h = OpenProcess(0x1000, false, pid);
            if (h == IntPtr.Zero) return null;
            try {
                var sb = new StringBuilder(1024);
                int n = sb.Capacity;
                if (!QueryFullProcessImageName(h, 0, sb, ref n)) return null;
                return sb.ToString();
            } finally { CloseHandle(h); }
        }
    }
}
'@ -Language CSharp
}

$mutexName = 'Global\FreeRO_FreeroCrashMonitor'
$mutex = New-Object System.Threading.Mutex($false, $mutexName)
if (-not $mutex.WaitOne(0)) {
    Write-Host 'Another freero crash monitor is already running.'
    exit 0
}

function Write-MonLog([string]$Msg) {
    if (-not (Test-Path -LiteralPath $ReportBase)) {
        New-Item -ItemType Directory -Path $ReportBase -Force | Out-Null
    }
    $line = '{0} {1}' -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Msg
    Add-Content -LiteralPath $MonitorLog -Value $line -Encoding UTF8
    Write-Host $line
}

function Get-MD5([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    return (Get-FileHash -LiteralPath $Path -Algorithm MD5).Hash
}

function Get-LocalDumpsStatus {
    $h = @{
        Present = $false
        DumpFolder = $DumpFolder
        DumpType = $null
        DumpCount = $null
    }
    if (Test-Path -LiteralPath $LocalDumpsKey) {
        $p = Get-ItemProperty -LiteralPath $LocalDumpsKey
        $h.Present = $true
        $h.DumpFolder = $p.DumpFolder
        $h.DumpType = $p.DumpType
        $h.DumpCount = $p.DumpCount
    }
    return $h
}

function Ensure-LocalDumpsRegistry {
    $st = Get-LocalDumpsStatus
    if (-not $st.Present) {
        Write-MonLog 'WARN: HKCU LocalDumps\freero.exe missing; creating defaults (DumpType=2, folder=%LOCALAPPDATA%\CrashDumps).'
        New-Item -Path $LocalDumpsKey -Force | Out-Null
        Set-ItemProperty -LiteralPath $LocalDumpsKey -Name DumpFolder -Value $DumpFolder
        Set-ItemProperty -LiteralPath $LocalDumpsKey -Name DumpType -Value 2 -Type DWord
        Set-ItemProperty -LiteralPath $LocalDumpsKey -Name DumpCount -Value 10 -Type DWord
        $st = Get-LocalDumpsStatus
    }
    if ($UseMiniDump -and $st.DumpType -ne 1) {
        Write-MonLog 'Switching LocalDumps DumpType to 1 (mini) per -UseMiniDump.'
        Set-ItemProperty -LiteralPath $LocalDumpsKey -Name DumpType -Value 1 -Type DWord
        $st.DumpType = 1
    }
    Write-MonLog ("LocalDumps: Present={0} DumpType={1} DumpCount={2} Folder={3}" -f $st.Present, $st.DumpType, $st.DumpCount, $st.DumpFolder)
    if (-not (Test-Path -LiteralPath $st.DumpFolder)) {
        New-Item -ItemType Directory -Path $st.DumpFolder -Force | Out-Null
        Write-MonLog "Created dump folder: $($st.DumpFolder)"
    }
    return $st
}

function Get-FreeroProcess {
    if (-not $script:announcedOtherFreero) { $script:announcedOtherFreero = @{} }
    if (-not $script:announcedUnreadable) { $script:announcedUnreadable = @{} }
    foreach ($p in @(Get-Process -Name 'freero' -ErrorAction SilentlyContinue)) {
        $path = $null
        try { $path = $p.Path } catch { $path = $null }
        if (-not $path) {
            try { $path = [FreeRoCrashMon.ImagePath]::Query($p.Id) } catch { $path = $null }
        }
        if (-not $path) {
            if (-not $script:announcedUnreadable.ContainsKey($p.Id)) {
                $script:announcedUnreadable[$p.Id] = $true
                Write-MonLog "WARN: freero pid=$($p.Id) image path unreadable; not tracking"
            }
            continue
        }
        if ($path -ieq $FreeroExe) { $p }
        elseif (-not $script:announcedOtherFreero.ContainsKey($p.Id)) {
            $script:announcedOtherFreero[$p.Id] = $true
            Write-MonLog "skip other freero pid=$($p.Id) path=$path"
        }
    }
}

function Get-CrashEvents([datetime]$Since, [datetime]$Until) {
    $events = New-Object System.Collections.Generic.List[object]
    $logNames = @('Application', 'System')
    foreach ($log in $logNames) {
        try {
            $ev = Get-WinEvent -FilterHashtable @{
                LogName   = $log
                StartTime = $Since
                EndTime   = $Until.AddMinutes(1)
            } -ErrorAction Stop
            foreach ($e in $ev) {
                $msg = $e.Message
                if ($msg -notmatch 'freero') { continue }
                $events.Add([ordered]@{
                    Log       = $log
                    Time      = $e.TimeCreated.ToString('yyyy-MM-dd HH:mm:ss.fff')
                    Id        = $e.Id
                    Provider  = $e.ProviderName
                    Level     = $e.LevelDisplayName
                    Message   = $msg
                })
            }
        }
        catch {
            if ($_.Exception.Message -notmatch 'No events were found') {
                Write-MonLog "Get-WinEvent $log : $($_.Exception.Message)"
            }
        }
    }
    return $events
}

function Parse-AppCrashSummary($events) {
    $summary = [ordered]@{
        HasAppCrash     = $false
        ExceptionCode   = $null
        FaultingModule  = $null
        FaultOffset     = $null
        FaultAddress    = $null
        PCH             = $null
        Version         = $null
        EventIds        = @()
    }
    foreach ($e in $events) {
        if ($e.Id -in 1000, 1001, 1002) { $summary.EventIds += $e.Id }
        $m = $e.Message
        if ($m -match 'Exception code:\s*(0x[0-9a-fA-F]+)' -or $m -match '例外狀況代碼:\s*(0x[0-9a-fA-F]+)') { $summary.ExceptionCode = $Matches[1] }
        if ($m -match 'Faulting application name:\s*freero' -or $m -match '失敗的應用程式名稱:\s*freero') { $summary.HasAppCrash = $true }
        if ($m -match 'Faulting module name:\s*([^\s,，]+)' -or $m -match '失敗的模組名稱:\s*([^\s,，]+)') { $summary.FaultingModule = $Matches[1] }
        if ($m -match 'Fault offset:\s*(0x[0-9a-fA-F]+)' -or $m -match '錯誤位移:\s*(0x[0-9a-fA-F]+)') { $summary.FaultOffset = $Matches[1] }
        if ($m -match 'Faulting module path:\s*(\S+)') { }
        if ($m -match 'Faulting application path:\s*(\S+)') { }
        if ($m -match '(PCH_[^\s\r\n]+)') { if (-not $summary.PCH) { $summary.PCH = $Matches[1] } }
        if ($m -match 'version\s+(\d+\.\d+\.\d+\.\d+)', 'IgnoreCase') { $summary.Version = $Matches[1] }
        if ($m -match 'Faulting module name:\s*(\S+).*Fault offset:\s*(0x[0-9a-fA-F]+)') { }
    }
    if ($summary.EventIds.Count -gt 0) { $summary.HasAppCrash = $true }
    return $summary
}

function Copy-NewDumpFiles([string]$DestDir, [datetime]$NotBefore, [hashtable]$SeenDumpKeys) {
    $copied = New-Object System.Collections.Generic.List[string]
    $folders = @($DumpFolder)
    $werQueue = Join-Path $env:LOCALAPPDATA 'Microsoft\Windows\WER\ReportQueue'
    if (Test-Path -LiteralPath $werQueue) { $folders += $werQueue }
    foreach ($folder in $folders) {
        if (-not (Test-Path -LiteralPath $folder)) { continue }
        Get-ChildItem -LiteralPath $folder -Recurse -File -ErrorAction SilentlyContinue |
            Where-Object {
                ($_.Name -match 'freero' -or $_.Extension -eq '.dmp') -and
                $_.LastWriteTime -ge $NotBefore.AddMinutes(-1)
            } |
            ForEach-Object {
                $key = $_.FullName + '|' + $_.LastWriteTime.Ticks
                if ($SeenDumpKeys.ContainsKey($key)) { return }
                $SeenDumpKeys[$key] = $true
                $dest = Join-Path $DestDir $_.Name
                if (Test-Path -LiteralPath $dest) {
                    $dest = Join-Path $DestDir ("{0}_{1}{2}" -f [IO.Path]::GetFileNameWithoutExtension($_.Name), (Get-Date -Format 'HHmmss'), $_.Extension)
                }
                try {
                    Copy-Item -LiteralPath $_.FullName -Destination $dest -Force
                    $copied.Add($dest)
                }
                catch {
                    Write-MonLog "Copy dump failed: $($_.FullName) -> $($_.Exception.Message)"
                    $copied.Add("(copy failed) $($_.FullName)")
                }
            }
    }
    return $copied
}

function Get-LogTail([string]$Path, [int]$Lines) {
    if (-not (Test-Path -LiteralPath $Path)) { return @("(file missing)") }
    try {
        return Get-Content -LiteralPath $Path -Tail $Lines -Encoding Default -ErrorAction Stop
    }
    catch {
        return @("(read failed: $($_.Exception.Message))")
    }
}

function New-CrashReport([int]$ProcessId, [nullable[int]]$ExitCode, [datetime]$SessionStart, [datetime]$EndTime) {
    $since = $EndTime.AddMinutes(-2)
    $reportDir = Join-Path $ReportBase (Get-Date -Format 'yyyyMMdd_HHmmss')
    New-Item -ItemType Directory -Path $reportDir -Force | Out-Null

    $events = Get-CrashEvents -Since $since -Until $EndTime
    $crashSum = Parse-AppCrashSummary -events $events

    $script:globalSeenDumps = if ($script:globalSeenDumps) { $script:globalSeenDumps } else { @{} }
    $dumps = Copy-NewDumpFiles -DestDir $reportDir -NotBefore $since -SeenDumpKeys $script:globalSeenDumps

    $uiTail = Get-LogTail -Path $FreeroUiLog -Lines 80
    $uiTailPath = Join-Path $reportDir 'FreeRO_UI.log.tail.txt'
    [IO.File]::WriteAllLines($uiTailPath, $uiTail, (New-Object Text.UTF8Encoding($true)))

    $meta = [ordered]@{
        EndTime           = $EndTime.ToString('yyyy-MM-dd HH:mm:ss')
        SessionStart      = $SessionStart.ToString('yyyy-MM-dd HH:mm:ss')
        ProcessId         = $ProcessId
        ExitCode          = $ExitCode
        FreeroExe         = $FreeroExe
        FreeroExeMtime    = if (Test-Path $FreeroExe) { (Get-Item $FreeroExe).LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss') } else { $null }
        FreeroExeMD5      = Get-MD5 $FreeroExe
        FreeRO_UI_MD5     = Get-MD5 $FreeroUiDll
        FreeRO_UI_Size    = if (Test-Path $FreeroUiDll) { (Get-Item $FreeroUiDll).Length } else { $null }
        FreeRO_UI_Mtime   = if (Test-Path $FreeroUiDll) { (Get-Item $FreeroUiDll).LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss') } else { $null }
        LocalDumps        = Get-LocalDumpsStatus
        CrashSummary      = $crashSum
        DumpsCopied       = @($dumps)
        ReportDirectory   = $reportDir
    }

    $jsonPath = Join-Path $reportDir 'events.json'
    ($meta | ConvertTo-Json -Depth 6) | Set-Content -LiteralPath $jsonPath -Encoding UTF8

    $evJson = Join-Path $reportDir 'win_events.json'
    if ($events.Count -gt 0) {
        ($events | ConvertTo-Json -Depth 4) | Set-Content -LiteralPath $evJson -Encoding UTF8
    }

    $reportPath = Join-Path $reportDir 'report.txt'
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.AppendLine('=== FreeRO freero 閃退監控報告 ===')
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine("結束時間：$($meta.EndTime)")
    [void]$sb.AppendLine("本次啟動：$($meta.SessionStart)")
    [void]$sb.AppendLine("PID：$ProcessId  ExitCode：$(if ($null -eq $ExitCode) { '(未取得)' } else { $ExitCode })")
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('--- 程式檔案 ---')
    [void]$sb.AppendLine("freero.exe 修改時間：$($meta.FreeroExeMtime)")
    [void]$sb.AppendLine("freero.exe MD5：$($meta.FreeroExeMD5)")
    [void]$sb.AppendLine("FreeRO_UI.dll MD5：$($meta.FreeRO_UI_MD5)  大小：$($meta.FreeRO_UI_Size)  修改：$($meta.FreeRO_UI_Mtime)")
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('--- Windows 事件（結束前約 2 分鐘內，含 freero）---')
    if ($crashSum.HasAppCrash) {
        [void]$sb.AppendLine('偵測到 APPCRASH / Application Error 相關事件。')
        [void]$sb.AppendLine("例外碼：$($crashSum.ExceptionCode)")
        [void]$sb.AppendLine("故障模組：$($crashSum.FaultingModule)")
        [void]$sb.AppendLine("Fault offset：$($crashSum.FaultOffset)")
        if ($crashSum.PCH) { [void]$sb.AppendLine("PCH：$($crashSum.PCH)") }
        [void]$sb.AppendLine("事件 ID：$($crashSum.EventIds -join ', ')")
    }
    else {
        [void]$sb.AppendLine('近 2 分鐘內未找到明確 APPCRASH（可能為自行結束、被工作管理員結束、或事件尚未寫入）。')
        if ($events.Count -gt 0) {
            [void]$sb.AppendLine("仍收集到 $($events.Count) 則含 freero 的事件，詳見 win_events.json。")
        }
    }
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('--- 記憶體傾印 ---')
    $ld = $meta.LocalDumps
    [void]$sb.AppendLine("LocalDumps：DumpType=$($ld.DumpType) 資料夾=$($ld.DumpFolder)")
    if ($dumps.Count -gt 0) {
        foreach ($d in $dumps) { [void]$sb.AppendLine("已複製：$d") }
    }
    else {
        [void]$sb.AppendLine('本次未複製到新的 .dmp（目錄可能仍為空）。')
        [void]$sb.AppendLine('備案：① 以系統管理員新增 HKLM\...\LocalDumps\freero.exe；② 執行監控時加 -UseMiniDump 改 DumpType=1；③ 確認 nProtect/GameGuard 未阻擋 WER；④ 再崩後用 WinDbg 開啟已產生的 dmp 或手動 ADPlus／ProcDump。')
    }
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine('--- FreeRO_UI.log 末尾（80 行）---')
    foreach ($l in $uiTail) { [void]$sb.AppendLine($l) }
    [void]$sb.AppendLine('')
    [void]$sb.AppendLine("完整 JSON：$jsonPath")
    [void]$sb.AppendLine("報告目錄：$reportDir")

    [IO.File]::WriteAllText($reportPath, $sb.ToString(), (New-Object Text.UTF8Encoding($true)))
    Write-MonLog "Crash report written: $reportPath"
    return $reportDir
}

# --- main ---
if (-not (Test-Path -LiteralPath $FreeroExe)) {
    Write-MonLog "ERROR: freero.exe not found: $FreeroExe"
    exit 1
}

$ldStatus = Ensure-LocalDumpsRegistry
$script:globalSeenDumps = @{}
foreach ($f in (Get-ChildItem -LiteralPath $DumpFolder -Filter '*freero*' -ErrorAction SilentlyContinue)) {
    $script:globalSeenDumps[$f.FullName + '|' + $f.LastWriteTime.Ticks] = $true
}

Write-MonLog "Monitor started. GameRoot=$GameRoot PollSec=$PollSec HeartbeatSec=$(if ($NoHeartbeat) { 'off' } else { $HeartbeatSec })"
Write-MonLog "PID monitor shell=$PID  Reports=$ReportBase"

$tracked = @{}
$lastHeartbeat = [datetime]::MinValue

# Try WMI stop trace for exit status (best-effort)
$global:FreeroWmiLastStop = $null
$wmiSub = $null
try {
    $q = "SELECT * FROM Win32_ProcessStopTrace"
    $wmiSub = Register-WmiEvent -Query $q -SourceIdentifier 'FreeroStopTrace' -Action {
        $e = $Event.SourceEventArgs.NewEvent
        if ($e.ProcessName -ne 'freero.exe') { return }
        $global:FreeroWmiLastStop = @{
            ProcessId  = $e.ProcessID
            ExitStatus = $e.ExitStatus
            Time       = Get-Date
        }
    } -ErrorAction Stop
    Write-MonLog 'WMI Win32_ProcessStopTrace registered (exit code hint).'
}
catch {
    Write-MonLog "WMI ProcessStopTrace unavailable: $($_.Exception.Message) (will use event log only)."
}

while ($true) {
    $procs = @(Get-FreeroProcess)
    $now = Get-Date
    $seen = @{}

    foreach ($proc in $procs) {
        if (-not $proc) { continue }
        $seen[$proc.Id] = $true
        if (-not $tracked.ContainsKey($proc.Id)) {
            $sessionStart = $now
            try { $sessionStart = $proc.StartTime } catch { $sessionStart = $now }
            $tracked[$proc.Id] = $sessionStart
            if ($global:FreeroWmiLastStop -and $global:FreeroWmiLastStop.ProcessId -eq $proc.Id) {
                $global:FreeroWmiLastStop = $null
            }
            Write-MonLog "freero STARTED pid=$($proc.Id) start=$($sessionStart.ToString('yyyy-MM-dd HH:mm:ss'))"
        }
    }

    foreach ($oldPid in @($tracked.Keys)) {
        if ($seen.ContainsKey($oldPid)) { continue }
        $sessionStart = $tracked[$oldPid]
        Write-MonLog "freero ENDED (was pid=$oldPid)"
        Start-Sleep -Seconds 2
        $exitCodeGuess = $null
        if ($global:FreeroWmiLastStop -and $global:FreeroWmiLastStop.ProcessId -eq $oldPid) {
            $exitCodeGuess = $global:FreeroWmiLastStop.ExitStatus
            Write-MonLog "WMI ExitStatus=$exitCodeGuess"
        }
        $rep = New-CrashReport -ProcessId $oldPid -ExitCode $exitCodeGuess -SessionStart $sessionStart -EndTime $now
        Write-MonLog "Open folder: $rep"
        $tracked.Remove($oldPid)
    }

    if (-not $NoHeartbeat -and $tracked.Count -gt 0 -and ($now - $lastHeartbeat).TotalSeconds -ge $HeartbeatSec) {
        $bits = foreach ($id in $tracked.Keys) {
            $up = [math]::Round(($now - $tracked[$id]).TotalMinutes, 1)
            "pid=$id up=${up}m"
        }
        Write-MonLog ("freero alive " + ($bits -join '; '))
        $lastHeartbeat = $now
    }

    Start-Sleep -Seconds $PollSec
}