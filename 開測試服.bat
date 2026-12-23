@echo off
setlocal
cd /d "%~dp0"
set TM=C:\Users\adi\Desktop\test_mysql
echo [Test] check conf: no 3306 / no live DB account ...
findstr /R /I /C:"_port: *3306" /C:"_id: *wxyz0215" conf\inter_athena.conf conf\import\inter_conf.txt >nul
if not errorlevel 1 (
  echo [REFUSED] test conf still points to live DB 3306 / wxyz0215. Not starting.
  pause
  exit /b 1
)
findstr /R /C:"^ *[a-z_]*_port: *3308" conf\inter_athena.conf >nul
if errorlevel 1 (
  echo [REFUSED] inter_athena.conf has no 3308 DB port. Not starting.
  pause
  exit /b 1
)
netstat -ano | findstr /C:"127.0.0.1:3308" | findstr LISTENING >nul
if errorlevel 1 (
  echo [Test] starting Test MySQL 3308 ...
  start "Test-MySQL-3308" /belownormal C:\xampp\mysql\bin\mysqld.exe --defaults-file=%TM%\my.ini --console
  timeout /t 8 /nobreak >nul
)
netstat -ano | findstr /C:"127.0.0.1:3308" | findstr LISTENING >nul
if errorlevel 1 (
  echo [REFUSED] Test MySQL 3308 not running. Check %TM%\mysql_error.log
  pause
  exit /b 1
)
echo [Test] OK. Starting test servers (ports login 6901 / char 6122 / map 5122)
start "Test-Login-Server" cmd /k login-server.exe
timeout /t 3 /nobreak >nul
start "Test-Char-Server" cmd /k char-server.exe
timeout /t 3 /nobreak >nul
start "Test-Map-Server" cmd /k map-server.exe
endlocal