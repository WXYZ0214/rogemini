@echo off
setlocal
cd /d "%~dp0"

set "SCRIPT=%~dp0map_packet_proxy.py"
if not exist "%SCRIPT%" (
    echo ERROR: missing %SCRIPT%
    pause
    exit /b 1
)

where python >nul 2>&1
if %errorlevel% equ 0 (
    python "%SCRIPT%"
    goto :done
)

where py >nul 2>&1
if %errorlevel% equ 0 (
    py -3 "%SCRIPT%" --guild-only
    goto :done
)

echo ERROR: python not found.
pause
exit /b 1

:done
if errorlevel 1 pause
endlocal

