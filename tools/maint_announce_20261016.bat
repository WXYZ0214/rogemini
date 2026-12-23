@echo off
cd /d C:\Users\adi\Desktop\Pandas-1.2.4
if not exist logs mkdir logs
powershell -NoProfile -ExecutionPolicy Bypass -File "C:\Users\adi\Desktop\Pandas-1.2.4\tools\maint_announce_20261016.ps1" >> "C:\Users\adi\Desktop\Pandas-1.2.4\logs\maint_announce_20261016_bat.log" 2>&1