# Copy talent web backend (tools/talent/php + tools/talent/web) to C:\xampp\htdocs\talent\
# Only touches htdocs\talent (never patch / webdata / D:\rogrf). Re-run after editing PHP/JS/CSS/talent_nodes.json.
param([string]$Dest = "C:\xampp\htdocs\talent")

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
New-Item -ItemType Directory -Force -Path $Dest | Out-Null

$files = @(
    @("php\index.php", "index.php"),
    @("php\api.php", "api.php"),
    @("php\lib.php", "lib.php"),
    @("php\.htaccess", ".htaccess"),
    @("web\talent.js", "talent.js"),
    @("web\talent.css", "talent.css"),
    @("web\talent_nodes.json", "talent_nodes.json"),
    @("web\talent_skills.json", "talent_skills.json")
)
foreach ($f in $files) {
    $src = Join-Path $root $f[0]
    $dst = Join-Path $Dest $f[1]
    [System.IO.File]::Copy($src, $dst, $true)
    "{0,-20} {1}" -f $f[1], (Get-FileHash $dst -Algorithm MD5).Hash
}
