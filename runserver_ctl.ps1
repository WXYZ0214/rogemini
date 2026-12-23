# runserver.bat helper — only touch *-server.exe under $Root (never the other tree)
param(
    [Parameter(Mandatory = $true)][ValidateSet('pid', 'stop')][string]$Action,
    [Parameter(Mandatory = $true)][string]$Root,
    [Parameter(Mandatory = $true)][string]$Name
)
$ErrorActionPreference = 'SilentlyContinue'
$rootFull = [IO.Path]::GetFullPath($Root.TrimEnd('\', '/'))
Get-CimInstance Win32_Process |
    Where-Object {
        $_.Name -eq $Name -and
        $_.ExecutablePath -and
        ([IO.Path]::GetDirectoryName($_.ExecutablePath) -ieq $rootFull)
    } |
    ForEach-Object {
        if ($Action -eq 'pid') {
            $_.ProcessId
        }
        else {
            Stop-Process -Id $_.ProcessId -Force
            Write-Host "stopped $Name pid=$($_.ProcessId)"
        }
    }
