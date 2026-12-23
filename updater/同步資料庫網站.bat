@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Sync FluxCP DB site http://freero.duckdns.org/db/
echo Default src=prod (Kaifu). Test: --src test.
echo After 2026-12-03 cutover to Renewal: pass --renewal
echo yaml2sql may flash a console asking Y/N; the script auto-sends Y.
echo.
python "%~dp0同步資料庫網站.py" %*
set SYNC_EXIT=%ERRORLEVEL%
echo.
echo Generate skill lookup data
python "%~dp0產生技能資料.py"
echo.
if not "%SYNC_EXIT%"=="0" exit /b %SYNC_EXIT%
pause
