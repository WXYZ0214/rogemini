# 自由仙境更新登入器 v3 程式碼簽章（等主人買到憑證才用；現在不要用自簽憑證簽發布版）
# 此檔必須保持 UTF-8 with BOM（PowerShell 5.1 才不會把中文當 Big5 讀壞）。
#
# 用法 A：PFX 檔（舊式；2023-06 後新發的 OV/EV 多半改成硬體金鑰，不再給 pfx）
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\簽章_v3.ps1 -PfxPath D:\cert\freero.pfx
# 用法 B：硬體金鑰／USB Token／憑證存放區（輸入憑證指紋）
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\簽章_v3.ps1 -Thumbprint 0123ABCD...
# 可選：-File 指定 exe（預設 dist\自由仙境更新登入器_v3.exe）、-TimestampUrl 換時間戳記伺服器
param(
    [string]$PfxPath,
    [string]$Thumbprint,
    [string]$File = (Join-Path $PSScriptRoot 'dist\自由仙境更新登入器_v3.exe'),
    [string]$TimestampUrl = 'http://timestamp.digicert.com',
    [string]$Description = '自由仙境更新登入器'
)
$ErrorActionPreference = 'Stop'

if (-not $PfxPath -and -not $Thumbprint) { throw '請指定 -PfxPath 或 -Thumbprint 其中一個' }
if (-not (Test-Path -LiteralPath $File)) { throw "找不到要簽的檔案：$File" }

$signtool = Get-ChildItem 'C:\Program Files (x86)\Windows Kits\10\bin' -Recurse -Filter signtool.exe -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -match '\\x64\\' } | Sort-Object FullName -Descending | Select-Object -First 1
if (-not $signtool) { throw '找不到 signtool.exe（請安裝 Windows SDK）' }
Write-Host "signtool：$($signtool.FullName)"

$before = (Get-FileHash -LiteralPath $File -Algorithm MD5).Hash
$signArgs = @('sign', '/fd', 'SHA256', '/tr', $TimestampUrl, '/td', 'SHA256', '/d', $Description)
if ($PfxPath) {
    if (-not (Test-Path -LiteralPath $PfxPath)) { throw "找不到 PFX：$PfxPath" }
    $sec = Read-Host '請輸入 PFX 密碼（不會顯示、不會存檔）' -AsSecureString
    $plain = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sec))
    $signArgs += @('/f', $PfxPath, '/p', $plain)
} else {
    $signArgs += @('/sha1', $Thumbprint)
}
$signArgs += $File

& $signtool.FullName @args
$code = $LASTEXITCODE
$plain = $null
if ($code -ne 0) { throw "簽章失敗（signtool 結束碼 $code）" }

& $signtool.FullName verify /pa /v $File
if ($LASTEXITCODE -ne 0) { throw '驗證簽章失敗' }

$after = (Get-FileHash -LiteralPath $File -Algorithm MD5).Hash
Write-Host "簽章完成。MD5 $before -> $after"
Write-Host '提醒：簽完 MD5 會變，launcher_v3.json 與 record.md 要寫簽章後的 MD5；Defender 再掃一次。'
