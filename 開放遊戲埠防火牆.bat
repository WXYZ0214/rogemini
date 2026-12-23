@echo off
title FreeRO - Open Game Ports

net session >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Please right-click this file and choose "Run as administrator".
    echo.
    pause
    exit /b 1
)

echo Adding firewall rules for TCP 6900 / 6121 / 5121 / 3000 ...
echo.

netsh advfirewall firewall delete rule name="FreeRO-login-6900" >nul 2>&1
netsh advfirewall firewall delete rule name="FreeRO-char-6121" >nul 2>&1
netsh advfirewall firewall delete rule name="FreeRO-map-5121" >nul 2>&1
netsh advfirewall firewall delete rule name="FreeRO-web-3000" >nul 2>&1

netsh advfirewall firewall add rule name="FreeRO-login-6900" dir=in action=allow protocol=TCP localport=6900 profile=any
netsh advfirewall firewall add rule name="FreeRO-char-6121" dir=in action=allow protocol=TCP localport=6121 profile=any
netsh advfirewall firewall add rule name="FreeRO-map-5121" dir=in action=allow protocol=TCP localport=5121 profile=any
netsh advfirewall firewall add rule name="FreeRO-web-3000" dir=in action=allow protocol=TCP localport=3000 profile=any

echo.
echo Done. Ask your friend to restart the client and try again.
echo.
pause
