#Requires -Version 5.1
<#
.SYNOPSIS
  【已改用 Python】請改跑：python updater\pack_rogrf_split_grf.py
  本腳本保留作舊版 GrfCL 參考（無主控台會「控制代碼無效」，韓文路徑常失敗）。
.NOTES
  正式打包：pack_grf200.py + pack_rogrf_split_grf.py → D:\web_grf_out\web_data_XX.grf
#>
param(
  [string]$SourceData = 'D:\rogrf\data',
  [string]$OutDir = 'D:\web_grf_out',
  [string]$WorkRoot = 'D:\grf_work\packs',
  [string]$GrfCL = 'C:\Users\adi\Desktop\GrfCL_v1912\GrfCL\GrfCL.exe',
  [double]$TargetGB = 2.0,
  [double]$HardMaxGB = 2.55,
  [switch]$PlanOnly,
  [int]$OnlyPack = -1
)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$TargetBytes = [int64]($TargetGB * 1GB)
$HardMaxBytes = [int64]($HardMaxGB * 1GB)

function Get-DirBytes([string]$Path) {
  $r = cmd /c "dir /s /-c `"$Path`"" 2>$null | Select-String 'File\(s\)' | Select-Object -Last 1
  if ($null -eq $r) { return 0 }
  $t = $r.ToString()
  if ($t -match '([\d,]+)\s+File\(s\)\s+([\d,]+)\s+bytes') {
    return [int64]($Matches[2] -replace ',', '')
  }
  return 0
}

function New-Junction([string]$Link, [string]$Target) {
  if (Test-Path -LiteralPath $Link) {
    cmd /c "rmdir `"$Link`"" | Out-Null
  }
  $parent = Split-Path -Parent $Link
  if (-not (Test-Path -LiteralPath $parent)) {
    New-Item -ItemType Directory -Force -Path $parent | Out-Null
  }
  $ok = cmd /c "mklink /J `"$Link`" `"$Target`"" 2>&1
  if ($LASTEXITCODE -ne 0) { throw "mklink failed: $ok" }
}

# --- Collect packing units (relative to SourceData, always under data\...) ---
Write-Host 'Scanning folder sizes...'
$units = New-Object System.Collections.Generic.List[object]

$spriteRoot = Join-Path $SourceData 'sprite'
$robeDir = $null
Get-ChildItem -LiteralPath $spriteRoot -Directory | ForEach-Object {
  $bytes = Get-DirBytes $_.FullName
  # robe ~6.4GB / 148069 files — expand children instead of whole folder
  if ($bytes -gt (5GB)) {
    $robeDir = $_
    Get-ChildItem -LiteralPath $_.FullName -Directory | ForEach-Object {
      $b = Get-DirBytes $_.FullName
      if ($b -le 0) { return }
      $rel = 'sprite\' + $robeDir.Name + '\' + $_.Name
      $units.Add([pscustomobject]@{ Rel = $rel; Full = $_.FullName; Bytes = $b })
    }
    # loose files directly under robe (if any)
    $loose = Get-ChildItem -LiteralPath $_.FullName -File -EA SilentlyContinue
    if ($loose) {
      $sum = ($loose | Measure-Object Length -Sum).Sum
      if ($sum -gt 0) {
        # pack whole robe root files via a tiny marker unit — skip; rare
      }
    }
  }
  elseif ($bytes -gt 0) {
    $units.Add([pscustomobject]@{ Rel = ('sprite\' + $_.Name); Full = $_.FullName; Bytes = $bytes })
  }
}

$texRoot = Join-Path $SourceData 'texture'
Get-ChildItem -LiteralPath $texRoot -Directory | ForEach-Object {
  $bytes = Get-DirBytes $_.FullName
  if ($bytes -le 0) { return }
  $units.Add([pscustomobject]@{ Rel = ('texture\' + $_.Name); Full = $_.FullName; Bytes = $bytes })
}

# other top-level (not sprite/texture/System-like client-only)
$skipTop = @('sprite', 'texture')
Get-ChildItem -LiteralPath $SourceData -Directory | Where-Object { $skipTop -notcontains $_.Name } | ForEach-Object {
  $bytes = Get-DirBytes $_.FullName
  if ($bytes -le 0) { return }
  # skip empty-ish
  $units.Add([pscustomobject]@{ Rel = $_.Name; Full = $_.FullName; Bytes = $bytes })
}

# First-fit decreasing
$sorted = $units | Sort-Object Bytes -Descending
$bins = @()
foreach ($u in $sorted) {
  if ($u.Bytes -gt $HardMaxBytes) {
    Write-Warning ("Unit exceeds hard max ({0:N2} GB): {1}" -f ($u.Bytes/1GB), $u.Rel)
  }
  $placed = $false
  for ($i = 0; $i -lt $bins.Count; $i++) {
    if (($bins[$i].Bytes + $u.Bytes) -le $TargetBytes -or
        (($bins[$i].Bytes + $u.Bytes) -le $HardMaxBytes -and $bins[$i].Bytes -lt $TargetBytes)) {
      $bins[$i].Units.Add($u)
      $bins[$i].Bytes += $u.Bytes
      $placed = $true
      break
    }
  }
  if (-not $placed) {
    $list = New-Object System.Collections.Generic.List[object]
    $list.Add($u)
    $bins += [pscustomobject]@{ Index = $bins.Count + 1; Bytes = $u.Bytes; Units = $list }
  }
}

$planPath = Join-Path $OutDir 'pack_plan.txt'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
$plan = New-Object System.Text.StringBuilder
[void]$plan.AppendLine(("Generated {0}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')))
[void]$plan.AppendLine(("Source={0}" -f $SourceData))
[void]$plan.AppendLine(("TargetGB={0} HardMaxGB={1} Packs={2} Units={3}" -f $TargetGB, $HardMaxGB, $bins.Count, $units.Count))
[void]$plan.AppendLine('')
foreach ($b in $bins) {
  [void]$plan.AppendLine(("=== web_data_{0:D2}.grf  ({1:N2} GB, {2} units) ===" -f $b.Index, ($b.Bytes/1GB), $b.Units.Count))
  foreach ($u in ($b.Units | Sort-Object Rel)) {
    [void]$plan.AppendLine(("  {0,8:N2} GB  data\{1}" -f ($u.Bytes/1GB), $u.Rel))
  }
  [void]$plan.AppendLine('')
}
[IO.File]::WriteAllText($planPath, $plan.ToString(), [Text.UTF8Encoding]::new($false))
Write-Host ("Plan written: {0}  ({1} packs)" -f $planPath, $bins.Count)
Write-Host $plan.ToString()

if ($PlanOnly) { return }

function Pack-One($bin) {
  $name = ('web_data_{0:D2}.grf' -f $bin.Index)
  $grfPath = Join-Path $OutDir $name
  $stage = Join-Path $WorkRoot ('pack_{0:D2}' -f $bin.Index)
  $stageData = Join-Path $stage 'data'

  Write-Host ("`n==== Packing {0} ({1:N2} GB) ====" -f $name, ($bin.Bytes/1GB))
  if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Recurse -Force }
  New-Item -ItemType Directory -Force -Path $stageData | Out-Null

  foreach ($u in $bin.Units) {
    $link = Join-Path $stageData $u.Rel
    New-Junction $link $u.Full
  }

  if (Test-Path -LiteralPath $grfPath) { Remove-Item -LiteralPath $grfPath -Force }

  $bat = Join-Path $OutDir ('run_pack_{0:D2}.bat' -f $bin.Index)
  $log = Join-Path $OutDir ('pack_{0:D2}.log' -f $bin.Index)
  $done = Join-Path $OutDir ('pack_{0:D2}.done' -f $bin.Index)
  Remove-Item $log, $done -Force -EA SilentlyContinue

  $batBody = @"
@echo off
cd /d "$stage"
"$GrfCL" -breakOnExceptions true -makeGrf "$grfPath" data -close > "$log" 2>&1
echo DONE> "$done"
"@
  [IO.File]::WriteAllText($bat, $batBody, [Text.Encoding]::ASCII)

  $task = ('FreeRO_PackGRF_{0:D2}' -f $bin.Index)
  cmd /c "schtasks /Delete /TN $task /F >nul 2>&1"
  $create = cmd /c "schtasks /Create /TN $task /TR `"$bat`" /SC ONCE /ST 23:59 /RL LIMITED /F /IT"
  if ($LASTEXITCODE -ne 0) { throw "schtasks create failed: $create" }
  $run = cmd /c "schtasks /Run /TN $task"
  if ($LASTEXITCODE -ne 0) { throw "schtasks run failed: $run" }

  $deadline = (Get-Date).AddHours(3)
  $lastSize = -1
  $stable = 0
  while ((Get-Date) -lt $deadline) {
    Start-Sleep -Seconds 5
    if (Test-Path -LiteralPath $grfPath) {
      $sz = (Get-Item -LiteralPath $grfPath).Length
      if ($sz -gt 1024 -and $sz -eq $lastSize) {
        $stable++
        if ($stable -ge 3) { break }
      } else {
        $stable = 0
        $lastSize = $sz
      }
      Write-Host ("  ... {0} {1:N1} MB" -f $name, ($sz/1MB))
    } else {
      Write-Host '  ... waiting for GRF file'
    }
    # If GrfCL already stuck on Press any key after write
    if ((Test-Path -LiteralPath $done) -and (Test-Path -LiteralPath $grfPath)) { break }
  }

  Get-Process GrfCL -EA SilentlyContinue | Stop-Process -Force -EA SilentlyContinue
  cmd /c "schtasks /Delete /TN $task /F >nul 2>&1"

  if (-not (Test-Path -LiteralPath $grfPath) -or (Get-Item -LiteralPath $grfPath).Length -lt 1024) {
    throw ("Pack failed: {0}" -f $name)
  }
  Write-Host ("OK {0} = {1:N2} MB" -f $name, ((Get-Item -LiteralPath $grfPath).Length/1MB))
}

# Pack
$toRun = $bins
if ($OnlyPack -gt 0) {
  $toRun = @($bins | Where-Object { $_.Index -eq $OnlyPack })
  if (-not $toRun) { throw "Pack index $OnlyPack not found" }
}

New-Item -ItemType Directory -Force -Path $WorkRoot | Out-Null
foreach ($b in $toRun) {
  Pack-One $b
}

Write-Host "`nAll requested packs finished. See $planPath and $OutDir"
