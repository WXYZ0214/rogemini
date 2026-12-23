@echo off
chcp 950 >nul
setlocal EnableExtensions DisableDelayedExpansion
title 寄賣行SQL - consign_items / consign_payout / consign_log

rem ============================================================
rem  寄賣行SQL.bat
rem  建立寄賣行 (NPC 選單寄賣系統)所需資料表：
rem    consign_items  寄賣商品 (含精煉、卡片、隨機屬性、狀態)
rem    consign_payout 賣家暫存收益 (離線時入帳用)
rem    consign_log    寄賣紀錄
rem  使用 CREATE TABLE IF NOT EXISTS，只新增、不修改既有資料表。
rem  SQL 內容：同資料夾 寄賣行SQL.sql
rem  檔案編碼：Big5 無 BOM，CRLF 換行。請勿以 UTF-8 另存。
rem ============================================================

set "BATDIR=%~dp0"
set "CONF=%BATDIR%conf\inter_athena.conf"
set "CONF_IMPORT=%BATDIR%conf\import\inter_conf.txt"
set "SQLFILE=%BATDIR%寄賣行SQL.sql"
set "OUTFILE=%TEMP%\consign_sql_out_%RANDOM%.txt"
set "ERRFILE=%TEMP%\consign_sql_err_%RANDOM%.txt"

echo ==============================================
echo   寄賣行SQL：建立 consign_ 資料表
echo   consign_items / consign_payout / consign_log
echo ==============================================
echo.

if exist "%SQLFILE%" goto :have_sql
echo [失敗] 找不到 %SQLFILE%
echo.
pause
endlocal
exit /b 1

:have_sql
rem ---------- 資料庫連線設定 ----------
rem 預設值，之後由 inter_athena.conf 覆寫，再由 import\inter_conf.txt 覆寫
set "DB_HOST=127.0.0.1"
set "DB_PORT=3306"
set "DB_USER=ragnarok"
set "DB_PASS=CHANGE_ME"
set "DB_NAME=ragnarok"
call :readconf "%CONF%"
call :readconf "%CONF_IMPORT%"

rem ---------- 尋找 mysql.exe ----------
set "MYSQL="
for %%M in (mysql.exe) do set "MYSQL=%%~$PATH:M"
if not defined MYSQL if exist "C:\xampp\mysql\bin\mysql.exe" set "MYSQL=C:\xampp\mysql\bin\mysql.exe"
if not defined MYSQL if exist "C:\mysql\bin\mysql.exe" set "MYSQL=C:\mysql\bin\mysql.exe"
for /d %%D in ("%ProgramFiles%\MySQL\MySQL Server*") do if not defined MYSQL if exist "%%~D\bin\mysql.exe" set "MYSQL=%%~D\bin\mysql.exe"
for /d %%D in ("%ProgramFiles(x86)%\MySQL\MySQL Server*") do if not defined MYSQL if exist "%%~D\bin\mysql.exe" set "MYSQL=%%~D\bin\mysql.exe"
for /d %%D in ("C:\phpstudy\Extensions\MySQL*" "C:\phpstudy_pro\Extensions\MySQL*" "D:\phpstudy_pro\Extensions\MySQL*") do if not defined MYSQL if exist "%%~D\bin\mysql.exe" set "MYSQL=%%~D\bin\mysql.exe"
if defined MYSQL goto :found_mysql

echo.
echo ==============================================
echo   [失敗] 找不到 mysql.exe
echo ==============================================
echo   請安裝 MySQL 或 MariaDB 用戶端，
echo   或將 mysql.exe 所在資料夾加入 PATH。
echo.
pause
endlocal
exit /b 1

:found_mysql
rem 以環境變數傳遞密碼，避免出現在命令列
set "MYSQL_PWD=%DB_PASS%"
echo [資訊] mysql.exe：%MYSQL%
echo [資訊] 連線：%DB_USER%@%DB_HOST%:%DB_PORT%  資料庫：%DB_NAME%
echo.

rem ---------- 步驟 1：建立資料表 (已存在則略過)----------
echo [步驟 1] 執行 寄賣行SQL.sql (CREATE TABLE IF NOT EXISTS)...
"%MYSQL%" -h "%DB_HOST%" -P "%DB_PORT%" -u "%DB_USER%" "%DB_NAME%" < "%SQLFILE%" 2>"%ERRFILE%"
if errorlevel 1 goto :fail

rem ---------- 步驟 2：驗證 ----------
echo [步驟 2] 驗證資料表...
set "FOUND="
"%MYSQL%" -h "%DB_HOST%" -P "%DB_PORT%" -u "%DB_USER%" "%DB_NAME%" -N -B -e "SELECT COUNT(*) FROM information_schema.TABLES WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME IN ('consign_items','consign_payout','consign_log');" >"%OUTFILE%" 2>"%ERRFILE%"
if errorlevel 1 goto :fail
if exist "%OUTFILE%" set /p FOUND=<"%OUTFILE%"
if not "%FOUND%"=="3" goto :fail_verify

del "%OUTFILE%" >nul 2>nul
del "%ERRFILE%" >nul 2>nul
echo.
echo ==============================================
echo.
echo   [完成] 寄賣行資料表已就緒 (3 張)
echo.
echo ==============================================
echo.
pause
endlocal
exit /b 0

:fail_verify
echo 驗證未通過：information_schema 只找到 %FOUND% 張 consign_ 資料表 (應為 3)。>>"%ERRFILE%"
echo 請確認資料庫 %DB_NAME% 正確，且帳號有 CREATE 權限。>>"%ERRFILE%"

:fail
echo.
echo ==============================================
echo.
echo   [失敗] 寄賣行資料表未就緒
echo.
echo ==============================================
echo MySQL 錯誤訊息：
if exist "%ERRFILE%" type "%ERRFILE%"
del "%OUTFILE%" >nul 2>nul
del "%ERRFILE%" >nul 2>nul
echo.
echo 請檢查：1. 帳號密碼  2. 資料庫名稱  3. 帳號是否有 CREATE 權限
echo.
pause
endlocal
exit /b 1

rem ============================================================
rem  子程序
rem ============================================================

:readconf
rem 參數 1：設定檔位置。支援「key: value」格式，冒號後可有空白
if not exist "%~1" exit /b 0
echo [資訊] 讀取設定：%~1
for /f "usebackq tokens=1,* delims=: " %%a in (`findstr /b /c:"char_server_" "%~1"`) do (
  if not "%%b"=="" (
    if /i "%%a"=="char_server_ip" set "DB_HOST=%%b"
    if /i "%%a"=="char_server_port" set "DB_PORT=%%b"
    if /i "%%a"=="char_server_id" set "DB_USER=%%b"
    if /i "%%a"=="char_server_pw" set "DB_PASS=CHANGE_ME"
    if /i "%%a"=="char_server_db" set "DB_NAME=%%b"
  )
)
exit /b 0
