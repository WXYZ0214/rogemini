# ============================================================
# 部署腳本 — 將編譯完成的伺服器檔案部署到開服資料夾
# ============================================================
# 用法: 在 PowerShell 中執行
#   .\部署到開服資料夾.ps1
# ============================================================

$source = "C:\Users\adi\Desktop\Pandas-1.2.4"
$dest   = "C:\Users\adi\Desktop\開服"

# 只屬於正式服的檔（相對 $dest）：部署時一律保留正式現檔，不可用測服版覆寫
#   runserver.bat／runserver_ctl.ps1／tools\serv_run_logged.ps1：正式是每端獨立 PowerShell 視窗版，與測服不同
#   開服＋Bot.bat／啟動DiscordBot.bat／start_map_task.bat.unused：測服沒有
#   npc\scripts_custom.conf：正式載入清單刻意與測服不同，禁止整檔覆蓋
$prodOnlyFiles = @(
    "runserver.bat",
    "runserver_ctl.ps1",
    "tools\serv_run_logged.ps1",
    "開服＋Bot.bat",
    "啟動DiscordBot.bat",
    "start_map_task.bat.unused",
    "npc\scripts_custom.conf"
)
$prodOnlyBackup = @{}
foreach ($rel in $prodOnlyFiles) {
    $keepPath = Join-Path $dest $rel
    if (Test-Path -LiteralPath $keepPath) {
        $prodOnlyBackup[$rel] = [System.IO.File]::ReadAllBytes($keepPath)
    }
}

# 確保目標資料夾存在
if (-not (Test-Path $dest)) {
    New-Item -ItemType Directory -Path $dest -Force | Out-Null
}

Write-Host "=== 開始部署到開服資料夾 ===" -ForegroundColor Cyan
Write-Host "來源: $source"
Write-Host "目標: $dest"
Write-Host ""

# 1. 複製伺服器執行檔
Write-Host "[1/8] 複製伺服器執行檔..." -ForegroundColor Yellow
$exes = @(
    "login-server.exe",
    "char-server.exe",
    "map-server.exe",
    "web-server.exe"
)
foreach ($exe in $exes) {
    $srcFile = Join-Path $source $exe
    if (Test-Path $srcFile) {
        Copy-Item $srcFile $dest -Force
        Write-Host "  OK: $exe"
    } else {
        Write-Host "  警告: 找不到 $exe" -ForegroundColor Red
    }
}

# 2. 複製工具執行檔
Write-Host "[2/8] 複製工具執行檔..." -ForegroundColor Yellow
$tools = @(
    "mapcache.exe",
    "csv2yaml.exe",
    "yaml2sql.exe",
    "yamlupgrade.exe",
    "map-server-generator.exe"
)
foreach ($exe in $tools) {
    $srcFile = Join-Path $source $exe
    if (Test-Path $srcFile) {
        Copy-Item $srcFile $dest -Force
        Write-Host "  OK: $exe"
    }
}

# 3. 複製 DLL 檔案
Write-Host "[3/8] 複製 DLL 檔案..." -ForegroundColor Yellow
$dlls = @(
    "libmysql.dll",
    "pcre8.dll",
    "zlib.dll"
)
foreach ($dll in $dlls) {
    $srcFile = Join-Path $source $dll
    if (Test-Path $srcFile) {
        Copy-Item $srcFile $dest -Force
        Write-Host "  OK: $dll"
    }
}

# 4. 複製啟動腳本
Write-Host "[4/8] 複製啟動腳本..." -ForegroundColor Yellow
$bats = @(
    "runserver.bat",
    "logserv.bat",
    "charserv.bat",
    "mapserv.bat",
    "webserv.bat",
    "serv.bat"
)
foreach ($bat in $bats) {
    if ($prodOnlyFiles -contains $bat) {
        Write-Host "  略過（正式專屬）: $bat"
        continue
    }
    $srcFile = Join-Path $source $bat
    if (Test-Path $srcFile) {
        Copy-Item $srcFile $dest -Force
        Write-Host "  OK: $bat"
    }
}

# 5. 複製 conf 目錄
Write-Host "[5/8] 複製 conf 設定目錄..." -ForegroundColor Yellow
Copy-Item (Join-Path $source "conf") $dest -Recurse -Force
Write-Host "  OK: conf/"

# 6. 複製 db 目錄
Write-Host "[6/8] 複製 db 資料庫目錄..." -ForegroundColor Yellow
Copy-Item (Join-Path $source "db") $dest -Recurse -Force
Write-Host "  OK: db/"

# 7. 複製 npc 目錄
Write-Host "[7/8] 複製 npc 腳本目錄..." -ForegroundColor Yellow
Copy-Item (Join-Path $source "npc") $dest -Recurse -Force
Write-Host "  OK: npc/"

# 8. 複製 ServerController 控制器
Write-Host "[8/8] 複製 ServerController 控制器..." -ForegroundColor Yellow
$controllerBin = Join-Path $source "ServerController\bin\Release\net8.0-windows"
$controllerFiles = @(
    "自由仙境控制器.exe",
    "自由仙境控制器.dll",
    "自由仙境控制器.runtimeconfig.json",
    "自由仙境控制器.deps.json",
    "MySql.Data.dll",
    "BouncyCastle.Cryptography.dll",
    "Google.Protobuf.dll",
    "K4os.Compression.LZ4.Streams.dll",
    "K4os.Compression.LZ4.dll",
    "K4os.Hash.xxHash.dll",
    "System.IO.Pipelines.dll",
    "ZstdSharp.dll"
)
foreach ($f in $controllerFiles) {
    $srcFile = Join-Path $controllerBin $f
    if (Test-Path $srcFile) {
        Copy-Item $srcFile $dest -Force
        Write-Host "  OK: $f"
    }
}
# 複製 runtimes 執行階段
$runtimesDir = Join-Path $controllerBin "runtimes"
if (Test-Path $runtimesDir) {
    $destRuntimes = Join-Path $dest "runtimes"
    Copy-Item $runtimesDir $destRuntimes -Recurse -Force
    Write-Host "  OK: runtimes/"
}

# 也複製 sql-files（方便初次架設）
if (Test-Path (Join-Path $source "sql-files")) {
    Write-Host "複製 sql-files 目錄..." -ForegroundColor Yellow
    Copy-Item (Join-Path $source "sql-files") $dest -Recurse -Force
    Write-Host "  OK: sql-files/"
}

# 建立 log 目錄
if (-not (Test-Path (Join-Path $dest "log"))) {
    New-Item -ItemType Directory -Path (Join-Path $dest "log") -Force | Out-Null
    Write-Host "建立 log/ 目錄" -ForegroundColor Yellow
}

# 還原正式專屬檔（conf／db／npc 整個目錄複製時會蓋到）
Write-Host "還原正式專屬檔..." -ForegroundColor Yellow
foreach ($rel in $prodOnlyBackup.Keys) {
    $keepPath = Join-Path $dest $rel
    [System.IO.File]::WriteAllBytes($keepPath, $prodOnlyBackup[$rel])
    Write-Host "  保留正式版: $rel"
}

# 9. 還原正式環境對外 IP（Pandas 本機測試用 127.0.0.1，開服須對外）
Write-Host "[9/9] 還原正式環境 char_ip / map_ip..." -ForegroundColor Yellow
$prodIp = "freero.duckdns.org"
# 公會徽章：正式亦須無空白 WorldName（舊「Free RO」會讓客戶端無法寫 _tmpEmblem）
$prodServerName = "FreeRO"
$charConf = Join-Path $dest "conf\char_athena.conf"
$mapConf = Join-Path $dest "conf\map_athena.conf"
if (Test-Path $charConf) {
    $content = Get-Content $charConf -Raw -Encoding UTF8
    $content = $content -replace '(?m)^char_ip:\s*127\.0\.0\.1\s*$', "char_ip: $prodIp"
    $content = $content -replace '(?m)^server_name:\s*.+\s*$', "server_name: $prodServerName"
    [System.IO.File]::WriteAllText($charConf, $content, [System.Text.UTF8Encoding]::new($true))
    Write-Host "  OK: conf\char_athena.conf → char_ip $prodIp, server_name $prodServerName"
}
if (Test-Path $mapConf) {
    $content = Get-Content $mapConf -Raw -Encoding UTF8
    $content = $content -replace '(?m)^map_ip:\s*127\.0\.0\.1\s*$', "map_ip: $prodIp"
    [System.IO.File]::WriteAllText($mapConf, $content, [System.Text.UTF8Encoding]::new($true))
    Write-Host "  OK: conf\map_athena.conf → map_ip $prodIp (char_ip 維持 127.0.0.1 內部連線)"
}

# 10. 還原正式埠（Pandas import 為測試埠 6901/6122/5122）
Write-Host "[10/10] 還原正式環境 conf/import 埠..." -ForegroundColor Yellow
$prodLoginConf = Join-Path $dest "conf\import\login_conf.txt"
$prodCharConf = Join-Path $dest "conf\import\char_conf.txt"
$prodMapConf = Join-Path $dest "conf\import\map_conf.txt"
$prodWebConf = Join-Path $dest "conf\import\web_conf.txt"
if (Test-Path $prodLoginConf) {
    @"
# 正式對外埠（開服）
login_port: 6900
"@ | Set-Content $prodLoginConf -Encoding UTF8
    Write-Host "  OK: conf\import\login_conf.txt → 6900"
}
if (Test-Path $prodCharConf) {
    @"
# 正式對外埠（開服）
login_port: 6900
char_port: 6121
"@ | Set-Content $prodCharConf -Encoding UTF8
    Write-Host "  OK: conf\import\char_conf.txt → 6900/6121"
}
if (Test-Path $prodMapConf) {
    @"
# 正式對外埠（開服）
char_port: 6121
map_port: 5121
// 主控台指令（help、/b、/lb、reload*，見 src/map/map.cpp parse_console）
console: on
// FreeRO_UI 懸浮窗狀態檔（網站根目錄外；經 api/afui_test/s.php 讀取；未設定＝資料通道關閉）
afui_data_dir: C:/xampp/afui_test_data
"@ | Set-Content $prodMapConf -Encoding UTF8
    Write-Host "  OK: conf\import\map_conf.txt → 6121/5121 + console + afui_data_dir"
}
if (Test-Path $prodWebConf) {
    @"
# 正式對外埠（開服）
web_port: 3000
"@ | Set-Content $prodWebConf -Encoding UTF8
    Write-Host "  OK: conf\import\web_conf.txt → 3000"
}

Write-Host ""
Write-Host "=== 部署完成 ===" -ForegroundColor Green
Write-Host "開服資料夾: $dest"
Write-Host ""
Write-Host "啟動伺服器: 執行 $dest\自由仙境控制器.exe"
