# 2026-12-15 00:00 自動下架限時 7 天 18 種套卡箱（39665..39682）
$ErrorActionPreference = 'Stop'
$targets = @(
    'C:\Users\adi\Desktop\Pandas-1.2.4\db\import\item_cash.yml',
    'C:\Users\adi\Desktop\Pandas-1.2.4\db\import-tmpl\item_cash.yml',
    'C:\Users\adi\Desktop\開服\db\import\item_cash.yml'
)
foreach ($p in $targets) {
    if (Test-Path $p) {
        $txt = [System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8)
        $newTxt = [regex]::Replace($txt, '(?ms)[ \t]*# BEGIN_CARDSET_18_20261207.*?# END_CARDSET_18_20261207\r?\n', '')
        if ($newTxt -ne $txt) {
            $utf8NoBom = New-Object System.Text.UTF8Encoding($false)
            [System.IO.File]::WriteAllText($p, $newTxt, $utf8NoBom)
        }
    }
}
$proc = Get-CimInstance Win32_Process -Filter "Name='map-server.exe'" | Where-Object { $_.ExecutablePath -like '*\開服\*' } | Select-Object -First 1
if ($proc) {
    $tmp = Join-Path $env:TEMP 'console_reload_delist.py'
    Copy-Item 'C:\Users\adi\Desktop\Pandas-1.2.4\tools\console_reload.py' $tmp -Force
    $out = Join-Path $env:TEMP 'delist_reload.txt'
    python $tmp $proc.ProcessId 'admin:@reloaditemdb' $out 5
    python $tmp $proc.ProcessId 'admin:@kami [系統公告] 限時7天「18種職業套卡箱」販售時間已結束，已自動從商城下架！' $out 2
    Remove-Item $tmp, $out -ErrorAction SilentlyContinue
}