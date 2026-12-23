# 建置免安裝 MobEditor.exe（onedir）
# 用法：在 tools\MobEditor 下執行  .\build_exe.ps1

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

python -c "import tkinter,yaml; print('deps ok')"
if ($LASTEXITCODE -ne 0) {
    Write-Host "請先: pip install PyYAML"
    exit 1
}

$entry = Join-Path $PSScriptRoot "_entry.py"
@"
# -*- coding: utf-8 -*-
from mob_editor.app import main
if __name__ == '__main__':
    main()
"@ | Set-Content -Encoding UTF8 -Path $entry

python -m PyInstaller --noconfirm --clean --windowed --onedir --name MobEditor `
    --paths $PSScriptRoot `
    --hidden-import yaml `
    --hidden-import mob_editor `
    --hidden-import mob_editor.app `
    --hidden-import mob_editor.mob_db `
    --hidden-import mob_editor.spawn_db `
    --hidden-import mob_editor.fields `
    --hidden-import mob_editor.paths `
    --hidden-import mob_editor.report `
    --hidden-import mob_editor.item_db `
    --hidden-import mob_editor.item_edit `
    --hidden-import mob_editor.item_tab `
    --hidden-import mob_editor.drops_conf `
    $entry

if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$releaseDir = Join-Path $PSScriptRoot "release"
New-Item -ItemType Directory -Force -Path $releaseDir | Out-Null
Copy-Item -Force (Join-Path $PSScriptRoot "dist\MobEditor\MobEditor.exe") (Join-Path $releaseDir "MobEditor.exe") -ErrorAction SilentlyContinue

Write-Host "產出: $PSScriptRoot\dist\MobEditor\MobEditor.exe"
Write-Host "可再執行 .\sign_exe.ps1 自簽"
