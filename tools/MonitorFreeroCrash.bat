@echo off
REM FreeRO freero crash monitor launcher (ASCII)
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -NoExit -File "%~dp0monitor_freero_crash.ps1" %*
exit /b %ERRORLEVEL%