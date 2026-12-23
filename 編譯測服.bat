@echo off
chcp 950 >nul
title 編譯測服 Pandas-1.2.4
cd /d C:\Users\adi\Desktop\Pandas-1.2.4
echo ============================================
echo   編譯測服  C:\Users\adi\Desktop\Pandas-1.2.4
echo ============================================
echo.
powershell -NoProfile -Command "$p = Get-Process login-server,char-server,map-server,web-server -ErrorAction SilentlyContinue | Where-Object { $_.Path -like 'C:\Users\adi\Desktop\Pandas-1.2.4\*' }; if ($p) { exit 1 } else { exit 0 }"
if errorlevel 1 goto RUNNING
set "MSB=C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\MSBuild\Current\Bin\MSBuild.exe"
if not exist "%MSB%" goto NOMSB
echo 開始編譯：低優先權、最多 2 核心，不影響玩家。
echo 只改少量檔案約 1 到 3 分鐘，整個重編約 10 到 20 分鐘，請不要關閉這個視窗...
echo.
start "" /low /b /wait "%MSB%" rAthena.sln /p:Configuration=Release /p:Platform=Win32 /m:1 /p:CL_MPCount=2 /nodeReuse:false /v:minimal /nologo "/flp:logfile=build_log.txt;verbosity=normal"
if errorlevel 1 goto FAIL
echo.
echo ============================================
echo   編譯完成！ 0 個錯誤
echo ============================================
echo 執行檔修改時間：
powershell -NoProfile -Command "Get-Item login-server.exe,char-server.exe,map-server.exe,web-server.exe | Format-Table Name,LastWriteTime -AutoSize"
echo 現在可以重新開啟測服進遊戲測試。
goto END
:FAIL
echo.
echo ********************************************
echo   編譯失敗
echo ********************************************
echo 請往上找含有 error 的那一行，可以看到是哪個檔案第幾行。
echo 完整紀錄存在 C:\Users\adi\Desktop\Pandas-1.2.4\build_log.txt
goto END
:RUNNING
echo 測服還在執行中！
echo 請先關閉測服的 login / char / map / web 視窗，再重新雙擊這個檔案。
echo 正式服不受影響，不用關。
goto END
:NOMSB
echo 找不到編譯工具：
echo %MSB%
goto END
:END
echo.
pause
