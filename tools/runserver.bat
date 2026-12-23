@echo off
rem Auto-restart script for rAthena. Stop/status only match exe in THIS folder.
rem Never kill the other tree (Pandas vs production) by process name alone.

set SOURCE_DIR=%~dp0
cd /d "%SOURCE_DIR%"

if ["%~1"]==[""] (
 set "target=watch"
) else set target=%~1
echo "target=%target%"

set "login_running=false"
set "char_running=false"
set "web_running=false"
set "map_running=false"

if "%target%" == "status" (
 call :getStatus
) else if "%target%" == "watch" (
 call :Watch
) else if "%target%" == "stop" (
 call :Stop
) else if "%target%" == "start" (
 call :Start
)
goto :EOF

:Stop
echo "Stoping all serv"
call :stopLogin
call :stopChar
call :stopWeb
call :stopMap
goto :EOF

:Watch
echo "Starting all serv"
set "restart_mode=on"
call :startLogin
call :startChar
call :startWeb
call :startMap
goto :EOF

:Start
echo "Starting all serv"
set "restart_mode=off"
call :startLogin
call :startChar
call :startWeb
call :startMap
goto :EOF

:getStatus
echo "Getting status of all serv"
call :getLoginStatus
call :getCharStatus
call :getWebStatus
call :getMapStatus
if "%login_running%" == "false" ( echo "login_serv is not running"
) else echo "login_serv is running pid=%LoginServPID%"
if "%char_running%" == "false" ( echo "char_serv is not running"
) else echo "char_serv is running pid=%CharServPID%"
if "%web_running%" == "false" ( echo "web_serv is not running"
) else echo "web_serv is running pid=%WebServPID%"
if "%map_running%" == "false" ( echo "map_serv is not running"
) else echo "map_serv is running pid=%MapServPID%"
goto :EOF

:stopLogin
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runserver_ctl.ps1" stop "%~dp0." "login-server.exe"
goto :EOF

:stopChar
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runserver_ctl.ps1" stop "%~dp0." "char-server.exe"
goto :EOF

:stopWeb
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runserver_ctl.ps1" stop "%~dp0." "web-server.exe"
goto :EOF

:stopMap
C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runserver_ctl.ps1" stop "%~dp0." "map-server.exe"
goto :EOF

:startLogin
call :getLoginStatus
if "%login_running%" == "false" ( start cmd /k logserv.bat %restart_mode%
) else echo "Login serv is already running pid=%LoginServPID%"
goto :EOF

:startChar
call :getCharStatus
if "%char_running%" == "false" ( start cmd /k charserv.bat %restart_mode%
) else echo "Char serv is already running, pid=%CharServPID%"
goto :EOF

:startWeb
call :getWebStatus
if "%web_running%" == "false" ( start cmd /k webserv.bat %restart_mode%
) else echo "Web serv is already running, pid=%WebServPID%"
goto :EOF

:startMap
call :getMapStatus
if "%map_running%" == "false" ( start cmd /k mapserv.bat %restart_mode%
) else echo "Map serv is already running, pid=%MapServPID%"
goto :EOF

:getLoginStatus
set "LoginServPID="
set "login_running=false"
for /f "usebackq delims=" %%p in (`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runserver_ctl.ps1" pid "%~dp0." "login-server.exe"`) do (
  set "LoginServPID=%%p"
  set "login_running=true"
)
goto :EOF

:getCharStatus
set "CharServPID="
set "char_running=false"
for /f "usebackq delims=" %%p in (`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runserver_ctl.ps1" pid "%~dp0." "char-server.exe"`) do (
  set "CharServPID=%%p"
  set "char_running=true"
)
goto :EOF

:getWebStatus
set "WebServPID="
set "web_running=false"
for /f "usebackq delims=" %%p in (`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runserver_ctl.ps1" pid "%~dp0." "web-server.exe"`) do (
  set "WebServPID=%%p"
  set "web_running=true"
)
goto :EOF

:getMapStatus
set "MapServPID="
set "map_running=false"
for /f "usebackq delims=" %%p in (`C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0runserver_ctl.ps1" pid "%~dp0." "map-server.exe"`) do (
  set "MapServPID=%%p"
  set "map_running=true"
)
goto :EOF