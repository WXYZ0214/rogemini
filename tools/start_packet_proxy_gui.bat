@echo off
setlocal
cd /d "%~dp0"

set "GUI=%~dp0map_packet_proxy_gui.py"
if not exist "%GUI%" (
    echo ERROR: missing %GUI%
    pause
    exit /b 1
)

where python >nul 2>&1
if %errorlevel% equ 0 (
    pythonw "%GUI%"
    if errorlevel 1 python "%GUI%"
    goto :done
)

where py >nul 2>&1
if %errorlevel% equ 0 (
    py -3w "%GUI%"
    if errorlevel 1 py -3 "%GUI%"
    goto :done
)

echo ERROR: python not found.
pause
exit /b 1

:done
endlocal
