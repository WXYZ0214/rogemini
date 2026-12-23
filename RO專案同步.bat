@echo off
setlocal EnableExtensions DisableDelayedExpansion
REM RO Git sync. File encoding: CP950. Do not save as UTF-8.
REM Double-click = menu. Args: push / pull / sync [commit message]

cd /d "%~dp0"

set "COMMIT_MSG=%~2"
set "MODE=%~1"
set "INTERACTIVE=0"
if "%MODE%"=="" set "INTERACTIVE=1"

git --version >nul 2>&1
if errorlevel 1 (
    echo [錯誤] 找不到 git.exe，請先安裝 Git for Windows：
    echo   https://git-scm.com/download/win
    goto :FAIL
)

git rev-parse --is-inside-work-tree >nul 2>&1
if errorlevel 1 (
    echo [錯誤] 請把本檔放到專案根目錄（有 .git 的那層）再執行。
    goto :FAIL
)

for /f "delims=" %%i in ('git rev-parse --abbrev-ref HEAD') do set "BRANCH=%%i"

set "ACT="
if /i "%MODE%"=="push"     set "ACT=1"
if /i "%MODE%"=="upload"   set "ACT=1"
if /i "%MODE%"=="pull"     set "ACT=2"
if /i "%MODE%"=="download" set "ACT=2"
if /i "%MODE%"=="sync"     set "ACT=3"

if not defined ACT (
    echo ============================================
    echo   RO 專案 Git 同步工具    分支： %BRANCH%
    echo   只傳輸有變動的檔案
    echo ============================================
    echo   [1] 上傳   本機改動 -^> GitHub
    echo   [2] 下載   GitHub   -^> 本機
    echo   [3] 完整同步  先下載再上傳
    echo.
    set /p "ACT=請輸入 1 / 2 / 3 後按 Enter： "
)

if "%ACT%"=="1" goto :RUN_PUSH
if "%ACT%"=="2" goto :RUN_PULL
if "%ACT%"=="3" goto :RUN_SYNC
echo 無效選項。
goto :FAIL

:RUN_PULL
call :DO_PULL
if errorlevel 1 goto :FAIL
goto :ENDOK

:RUN_PUSH
call :DO_PUSH
if errorlevel 1 goto :FAIL
goto :ENDOK

:RUN_SYNC
call :DO_PULL
if errorlevel 1 goto :FAIL
call :DO_PUSH
if errorlevel 1 goto :FAIL
goto :ENDOK

:DO_PULL
    echo.
    echo [下載] 檢查遠端更新（分支 %BRANCH%）...
    git fetch origin
    if errorlevel 1 (
        echo [錯誤] 無法連線 GitHub，請檢查網路。
        exit /b 1
    )
    set "BEHIND=0"
    for /f "delims=" %%i in ('git rev-list --count %BRANCH%..origin/%BRANCH% 2^>nul') do set "BEHIND=%%i"
    if "%BEHIND%"=="0" (
        echo   已是最新，無需下載。
        exit /b 0
    )
    echo   遠端有 %BEHIND% 筆新提交，開始下載...
    git pull --ff-only origin %BRANCH%
    if errorlevel 1 (
        echo [錯誤] 無法快轉合併，本機與遠端有分歧。
        echo   請先備份改動，再執行 git stash 後重試下載。
        exit /b 1
    )
    echo   完成，本次更新的檔案：
    git diff --name-status "%BRANCH%@{1}..%BRANCH%" 2>nul
    exit /b 0

:DO_PUSH
    echo.
    echo [上傳] 檢查本機修改（分支 %BRANCH%）...
    set "DIRTY="
    for /f "delims=" %%i in ('git status --porcelain') do set "DIRTY=1"
    set "AHEAD=0"
    for /f "delims=" %%i in ('git rev-list --count origin/%BRANCH%..%BRANCH% 2^>nul') do set "AHEAD=%%i"
    if not defined COMMIT_MSG set "COMMIT_MSG=Sync update"
    if "%COMMIT_MSG%"=="" set "COMMIT_MSG=Sync update"
    if defined DIRTY (
        echo   以下檔案有變動，將提交上傳：
        git status -s
        echo.
        git add -A
        call :DO_COMMIT
        if errorlevel 1 exit /b 1
    ) else (
        if "%AHEAD%"=="0" (
            echo   沒有本機修改，也沒有未推送的提交。
            exit /b 0
        )
        echo   沒有新修改，但有 %AHEAD% 筆提交尚未推送。
    )
    git push origin %BRANCH%
    if errorlevel 1 (
        git push -u origin %BRANCH%
        if errorlevel 1 (
            echo [錯誤] 推送失敗，請檢查登入或網路。
            exit /b 1
        )
    )
    echo   上傳完成。
    exit /b 0


:DO_COMMIT
    rem COMMIT_MSG already set outside paren block. Write -F file then commit.
    set "MSGFILE=%TEMP%\ro_sync_commit_msg.txt"
    >"%MSGFILE%" echo(%COMMIT_MSG%
    for %%A in ("%MSGFILE%") do if %%~zA LEQ 2 >"%MSGFILE%" echo(Sync update
    echo   commit:
    type "%MSGFILE%"
    git commit -F "%MSGFILE%"
    if errorlevel 1 (
        del "%MSGFILE%" 2>nul
        echo [錯誤] 提交失敗。
        exit /b 1
    )
    del "%MSGFILE%" 2>nul
    exit /b 0

:ENDOK
    echo.
    echo [完成]
    if "%INTERACTIVE%"=="1" pause
    exit /b 0

:FAIL
    echo.
    echo [失敗] 請看上方訊息。
    pause
    exit /b 1
