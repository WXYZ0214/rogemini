@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === Build 自由仙境更新登入器_v2.exe ===
python -m PyInstaller --noconfirm "自由仙境更新登入器_v2.spec"
if errorlevel 1 (
  echo PyInstaller failed
  exit /b 1
)
python copy_launcher_v2.py
if errorlevel 1 exit /b 1
exit /b 0
