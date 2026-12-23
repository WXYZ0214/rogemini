# 套用自動練功訊息編碼修復（關閉 Cursor 中 pc.cpp / pc.hpp / script.cpp 分頁後執行）
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

function Deploy-File($src, $dest) {
    if (-not (Test-Path -LiteralPath $src)) { throw "Missing: $src" }
    Copy-Item -LiteralPath $src -Destination $dest -Force
    Write-Host "Deployed: $dest"
}

Deploy-File (Join-Path $root 'tools\pc.cpp.autofarm_msg_fixed') (Join-Path $root 'src\map\pc.cpp')
Deploy-File (Join-Path $root 'tools\pc.hpp.autofarm_msg_fixed') (Join-Path $root 'src\map\pc.hpp')
Deploy-File (Join-Path $root 'tools\script.cpp.autofarm_msg_fixed') (Join-Path $root 'src\map\script.cpp')

Write-Host ''
Write-Host '完成。請重新編譯 map-server（需關服）。msg 檔已寫入 conf/msg_conf/import/map_msg_conf.txt，重啟 map 即載入。'
