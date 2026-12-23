# Self-sign dist\MobEditor\MobEditor.exe
# Usage: .\sign_exe.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

$exe = Join-Path $PSScriptRoot "dist\MobEditor\MobEditor.exe"
if (-not (Test-Path $exe)) {
    Write-Host "EXE not found. Run .\build_exe.ps1 first."
    exit 1
}

$certStore = "Cert:\CurrentUser\My"
$subject = "CN=FreeRO MobEditor SelfSigned"
$cert = Get-ChildItem $certStore -CodeSigningCert -ErrorAction SilentlyContinue |
    Where-Object { $_.Subject -eq $subject } |
    Select-Object -First 1

if ($null -eq $cert) {
    Write-Host "Creating self-signed cert..."
    $cert = New-SelfSignedCertificate -Type CodeSigningCert -Subject $subject -CertStoreLocation $certStore -NotAfter (Get-Date).AddYears(5)
}

$result = Set-AuthenticodeSignature -FilePath $exe -Certificate $cert -TimestampServer "http://timestamp.digicert.com"
$result | Format-List Status, StatusMessage, SignerCertificate
Write-Host "Signed: $exe"
Write-Host "Note: SmartScreen may still warn. See README."
