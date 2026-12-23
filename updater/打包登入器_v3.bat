@echo off
rem Build launcher v3 (updater_v3.py) - no UPX, onefile, version info. Does NOT copy to patch or publish.
cd /d "%~dp0"
echo === Build launcher v3 (low priority) ===
start "" /belownormal /wait /b python -m PyInstaller --noconfirm --clean launcher_v3.spec
if errorlevel 1 (
  echo PyInstaller failed
  exit /b 1
)
start "" /belownormal /wait /b python build_v3_post.py %*
if errorlevel 1 (
  echo Post step reported a problem - check output above
  exit /b 1
)
echo Done. Output in dist\ . Not published - wait for owner to say publish.
exit /b 0
