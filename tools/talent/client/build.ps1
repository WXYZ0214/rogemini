# 天賦視窗：編譯 talent_hook.dll、talent_host.exe、talent_launcher.exe（Win32 / x86）
# - 低優先權（BelowNormal）、單一編譯器、不使用 /MP，避免吃滿 CPU
# - 自動下載 Microsoft.Web.WebView2 NuGet 套件到 ..\third_party\
# 用法：powershell -NoProfile -ExecutionPolicy Bypass -File .\build.ps1 [-Debug] [-WebView2Version 1.0.4258.31]

param(
    [string]$WebView2Version = '1.0.4258.31',
    [switch]$Debug
)

$ErrorActionPreference = 'Stop'
try { (Get-Process -Id $PID).PriorityClass = 'BelowNormal' } catch {}

$here      = Split-Path -Parent $MyInvocation.MyCommand.Path
$talentDir = Split-Path -Parent $here
$thirdDir  = Join-Path $talentDir 'third_party'
$pkgDir    = Join-Path $thirdDir "Microsoft.Web.WebView2.$WebView2Version"
$outDir    = Join-Path $here 'bin'
$objDir    = Join-Path $here 'obj'
$webSrc    = Join-Path $talentDir 'web'

# ---------- 1. WebView2 SDK ----------
$wvInclude = Join-Path $pkgDir 'build\native\include'
$wvLibDir  = Join-Path $pkgDir 'build\native\x86'
if (-not (Test-Path (Join-Path $wvInclude 'WebView2.h'))) {
    New-Item -ItemType Directory -Force $thirdDir | Out-Null
    $nuget = Get-Command nuget.exe -ErrorAction SilentlyContinue
    if ($nuget) {
        Write-Host "[SDK] nuget install Microsoft.Web.WebView2 $WebView2Version"
        & $nuget.Source install Microsoft.Web.WebView2 -Version $WebView2Version -OutputDirectory $thirdDir -NonInteractive | Out-Host
    } else {
        $url  = "https://www.nuget.org/api/v2/package/Microsoft.Web.WebView2/$WebView2Version"
        $zip  = Join-Path $thirdDir "Microsoft.Web.WebView2.$WebView2Version.zip"
        Write-Host "[SDK] 沒有 nuget.exe，改用 Invoke-WebRequest：$url"
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        Invoke-WebRequest -Uri $url -OutFile $zip -UseBasicParsing
        Expand-Archive -Path $zip -DestinationPath $pkgDir -Force
        Remove-Item $zip -Force
    }
}
foreach ($f in @((Join-Path $wvInclude 'WebView2.h'), (Join-Path $wvLibDir 'WebView2LoaderStatic.lib'))) {
    if (-not (Test-Path $f)) { throw "WebView2 SDK 缺檔：$f" }
}
Write-Host "[SDK] $pkgDir"

# ---------- 2. MSVC x86 環境 ----------
$vswhere = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe"
$vsPath = $null
if (Test-Path $vswhere) {
    $vsPath = & $vswhere -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
}
if (-not $vsPath) { $vsPath = "${env:ProgramFiles(x86)}\Microsoft Visual Studio\2022\BuildTools" }
$vcvars = Join-Path $vsPath 'VC\Auxiliary\Build\vcvars32.bat'
if (-not (Test-Path $vcvars)) { throw "找不到 vcvars32.bat：$vcvars" }

$envDump = cmd /c "`"$vcvars`" >nul 2>&1 && set"
foreach ($line in $envDump) {
    if ($line -match '^([^=]+)=(.*)$') { Set-Item -Path "env:$($Matches[1])" -Value $Matches[2] }
}
if ($env:VSCMD_ARG_TGT_ARCH -ne 'x86') { throw "vcvars32 沒有切到 x86（目前：$env:VSCMD_ARG_TGT_ARCH）" }
Write-Host "[MSVC] $env:VCToolsVersion  target=$env:VSCMD_ARG_TGT_ARCH  SDK=$env:WindowsSDKVersion"

# ---------- 3. 編譯（單一 cl、無 /MP） ----------
New-Item -ItemType Directory -Force $outDir, $objDir | Out-Null

$common = @('/nologo', '/std:c++17', '/EHsc', '/W3', '/utf-8', '/DUNICODE', '/D_UNICODE',
            '/DWIN32', '/D_WIN32_WINNT=0x0601', "/I$wvInclude", "/Fo$objDir\\")
if ($Debug) { $common += @('/Od', '/Zi', '/MTd', '/D_DEBUG', "/Fd$objDir\\") }
else        { $common += @('/O2', '/MT', '/DNDEBUG') }

function Invoke-Cl([string[]]$clArgs) {
    Write-Host "[cl] $($clArgs -join ' ')" -ForegroundColor DarkGray
    & cl.exe @clArgs
    if ($LASTEXITCODE -ne 0) { throw "cl 失敗（exit $LASTEXITCODE）" }
}

$sysLibs = @('user32.lib', 'gdi32.lib', 'ole32.lib', 'oleaut32.lib', 'shell32.lib', 'shlwapi.lib',
             'advapi32.lib', 'version.lib')

Write-Host "`n[1/3] talent_hook.dll"
Invoke-Cl ($common + @('/LD', (Join-Path $here 'talent_hook.cpp'), "/Fe$outDir\talent_hook.dll",
    '/link', '/MACHINE:X86', '/DLL', "/LIBPATH:$wvLibDir", 'WebView2LoaderStatic.lib') + $sysLibs)

Write-Host "`n[2/3] talent_host.exe"
Invoke-Cl ($common + @((Join-Path $here 'talent_host.cpp'), "/Fe$outDir\talent_host.exe",
    '/link', '/MACHINE:X86', '/SUBSYSTEM:WINDOWS', 'gdiplus.lib') + $sysLibs)

# talent_launcher.exe：測試用注入啟動器。必須 x86（注入 32 位元 freero）＋嵌入 requireAdministrator
# manifest（freero 需系統管理員；注入也需同權限），雙擊時會跳 UAC。
Write-Host "`n[3/3] talent_launcher.exe"
Invoke-Cl ($common + @((Join-Path $here 'talent_launcher.cpp'), "/Fe$outDir\talent_launcher.exe",
    '/link', '/MACHINE:X86', '/SUBSYSTEM:CONSOLE', '/MANIFEST:EMBED',
    "/MANIFESTUAC:level='requireAdministrator'") + $sysLibs)

# ---------- 4. 測試用網頁與設定 ----------
$webOut = Join-Path $outDir 'web'
New-Item -ItemType Directory -Force $webOut | Out-Null
Get-ChildItem $webSrc -File | ForEach-Object { [IO.File]::Copy($_.FullName, (Join-Path $webOut $_.Name), $true) }
$ini = Join-Path $here 'talent.ini'
if (Test-Path $ini) { [IO.File]::Copy($ini, (Join-Path $outDir 'talent.ini'), $true) }

Remove-Item (Join-Path $outDir '*.exp'), (Join-Path $outDir '*.lib') -ErrorAction SilentlyContinue

Write-Host "`n[完成] 輸出：$outDir"
Get-ChildItem $outDir -File | Select-Object Name, Length | Format-Table -AutoSize | Out-Host
$dumpbin = Get-Command dumpbin.exe -ErrorAction SilentlyContinue
if ($dumpbin) {
    foreach ($f in 'talent_hook.dll', 'talent_host.exe', 'talent_launcher.exe') {
        $m = (& dumpbin.exe /headers (Join-Path $outDir $f) | Select-String 'machine \(').ToString().Trim()
        Write-Host "  $f -> $m"
    }
}
