# 安全編譯：Win32 Release 整包 rAthena.sln，限制 CPU，避免編譯時玩家／本機遊戲 LAG
#   /m:N             同時編譯的專案數（預設 2）
#   /p:CL_MPCount=N  每個專案的編譯器數（預設 1）；vcxproj 開了 /MP，不限會吃滿全部核心
#   /t:Target        建置目標（Build / Rebuild / Clean，預設 Build）
#   /belownormal     低優先權執行，遊戲優先
#   /nodeReuse:false 編完不留 MSBuild 背景節點
# 用法：.\安全編譯.ps1        （最多約 2 核心）
#       .\安全編譯.ps1 -Target Rebuild
#       .\安全編譯.ps1 -Projects 2 -CompilersPerProject 2  （主人同意才可調高，上限 4×2）
param(
	[ValidateRange(1, 4)][int]$Projects = 2,
	[ValidateRange(1, 2)][int]$CompilersPerProject = 1,
	[ValidateSet('Build', 'Rebuild', 'Clean')][string]$Target = 'Build'
)

$msbuild = 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\MSBuild\Current\Bin\amd64\MSBuild.exe'
Set-Location -LiteralPath $PSScriptRoot

# 防範 MSVC /LTCG:incremental 跨模組內聯快取殘留舊 struct offset：編譯前清理 *.iobj 與 *.ipdb
Get-ChildItem -Path "$PSScriptRoot\.vs\build" -Include *.iobj,*.ipdb -Recurse -File -ErrorAction SilentlyContinue | Remove-Item -Force -ErrorAction SilentlyContinue

$buildArgs = "rAthena.sln /t:$Target /p:Configuration=Release /p:Platform=Win32 /m:$Projects /p:CL_MPCount=$CompilersPerProject /nodeReuse:false /verbosity:minimal"
Write-Host "安全編譯：[$Target] /m:$Projects × CL_MPCount=$CompilersPerProject（低優先權）"
cmd /c "start `"`" /b /wait /belownormal `"$msbuild`" $buildArgs"
exit $LASTEXITCODE
