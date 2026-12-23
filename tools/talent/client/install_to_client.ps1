# 把天賦視窗檔案複製到客戶端：C:\Users\adi\Desktop\自由仙境\talent\
# - 只寫入 talent\ 子資料夾，不碰客戶端其他任何檔案、不改 freero.exe
# - 不啟動遊戲、不注入、不發布（不碰 patch / webdata / D:\rogrf）
# - 既有的 talent.ini 不覆蓋（保留玩家／主人調過的設定）；加 -OverwriteIni 才覆蓋
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File .\install_to_client.ps1 [-ClientDir <路徑>] [-OverwriteIni]

param(
    [string]$ClientDir = 'C:\Users\adi\Desktop\自由仙境',
    [switch]$OverwriteIni
)

$ErrorActionPreference = 'Stop'
$here      = Split-Path -Parent $MyInvocation.MyCommand.Path
$talentDir = Split-Path -Parent $here
$binDir    = Join-Path $here 'bin'
$webSrc    = Join-Path $talentDir 'web'

if (-not (Test-Path (Join-Path $ClientDir 'freero.exe'))) { throw "不是客戶端資料夾（找不到 freero.exe）：$ClientDir" }
foreach ($f in 'talent_hook.dll', 'talent_host.exe') {
    if (-not (Test-Path (Join-Path $binDir $f))) { throw "缺少 $f，請先執行 build.ps1" }
}

$dest    = Join-Path $ClientDir 'talent'
$destWeb = Join-Path $dest 'web'
New-Item -ItemType Directory -Force $dest, $destWeb | Out-Null

$copied = @()
function Copy-One([string]$src, [string]$dst) {
    $full = [IO.Path]::GetFullPath($dst)
    if (-not $full.StartsWith([IO.Path]::GetFullPath($dest) + '\', [StringComparison]::OrdinalIgnoreCase)) {
        throw "拒絕寫到 talent\ 以外：$full"
    }
    [IO.File]::Copy($src, $full, $true)
    $script:copied += [pscustomobject]@{
        File = $full.Substring($ClientDir.Length + 1)
        Size = (Get-Item $full).Length
        MD5  = (Get-FileHash $full -Algorithm MD5).Hash
    }
}

Copy-One (Join-Path $binDir 'talent_hook.dll') (Join-Path $dest 'talent_hook.dll')
Copy-One (Join-Path $binDir 'talent_host.exe') (Join-Path $dest 'talent_host.exe')

$iniDst = Join-Path $dest 'talent.ini'
if ($OverwriteIni -or -not (Test-Path $iniDst)) { Copy-One (Join-Path $here 'talent.ini') $iniDst }
else { Write-Host "[略過] talent.ini 已存在（保留現有設定；要覆蓋請加 -OverwriteIni）" }

Get-ChildItem $webSrc -File | ForEach-Object { Copy-One $_.FullName (Join-Path $destWeb $_.Name) }

# WebView2Loader 已靜態連結進 talent_hook.dll（WebView2LoaderStatic.lib），不需要 WebView2Loader.dll

Write-Host "`n[完成] 已安裝到 $dest（未啟動遊戲、未注入、未發布）"
$copied | Format-Table -AutoSize | Out-Host
Write-Host "脫機測試：雙擊 $dest\talent_host.exe（模擬遊戲視窗），按 Alt+T；log 在 $dest\talent_hook.log"
