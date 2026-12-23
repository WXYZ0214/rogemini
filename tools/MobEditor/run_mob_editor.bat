@echo off
cd /d "%~dp0"
python -m mob_editor
if errorlevel 1 (
  echo.
  echo 啟動失敗。請確認已安裝 Python 3，且可執行: python -c "import tkinter,yaml"
  echo 若缺 PyYAML: pip install PyYAML
  pause
)
