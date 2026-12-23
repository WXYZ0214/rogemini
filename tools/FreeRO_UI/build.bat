@echo off
rem FreeRO_UI.dll 32-bit build (2026-10-18 autofarmfix2: no API hooks; WinHTTP polling)
rem Output: out\FreeRO_UI.dll  (does NOT copy anything into the game client folder)
setlocal
cd /d "%~dp0"
if not exist out mkdir out

call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvarsall.bat" x86
if errorlevel 1 goto :fail

rc /nologo /fo out\resource.res resource.rc
if errorlevel 1 goto :fail

cl /nologo /utf-8 /O2 /MD /LD /W3 /EHsc /D "WIN32" /D "NDEBUG" /D "_WINDOWS" /D "_USRDLL" /D "UNICODE" /D "_UNICODE" main.cpp out\resource.res user32.lib gdi32.lib winhttp.lib iphlpapi.lib advapi32.lib /Fo:out\ /Fe:out\FreeRO_UI.dll /link /DLL /RELEASE /Brepro /MACHINE:X86
if errorlevel 1 goto :fail

del out\*.obj out\*.exp out\*.lib out\*.res 2>nul
echo =======================================
echo out\FreeRO_UI.dll successfully compiled (x86)
echo =======================================
exit /b 0

:fail
echo Build failed!
exit /b 1
