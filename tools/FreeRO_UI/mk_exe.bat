@echo off
rem Build out\freero_froui_test.exe from the ORIGINAL client exe (default: %USERPROFILE%\Desktop\<client>\freero.exe.bak_pre_froui)
rem Usage: mk_exe.bat [original_exe output_exe]
setlocal
cd /d "%~dp0"
python make_test_exe.py %*
exit /b %errorlevel%
