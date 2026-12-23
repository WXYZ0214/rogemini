# 修復 pc.hpp 編譯錯誤：UTF-8 BOM + autotrade enum 註解改 ASCII
# 用法：關閉 Cursor 對 pc.hpp/pc.cpp 的鎖定後執行
$pcHpp = 'C:\Users\adi\Desktop\Pandas-1.2.4\src\map\pc.hpp'
$content = [System.IO.File]::ReadAllText($pcHpp, [System.Text.Encoding]::UTF8)
$content = $content -replace '// 离线挂机', '// offline autotrade'
$content = $content -replace '// 离开模式 \(AFK\)', '// AFK mode'
$content = $content -replace '// 普通模式', '// normal mode'
$utf8Bom = New-Object System.Text.UTF8Encoding $true
[System.IO.File]::WriteAllText($pcHpp, $content, $utf8Bom)
Write-Host 'pc.hpp fixed. Rebuild rAthena.sln Win32 Release.'
