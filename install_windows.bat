@echo off
setlocal EnableExtensions
title Orbit installer
rem Right-click > Run as administrator (needed for the Resolve scripts folder).
set "HERE=%~dp0"

net session >nul 2>&1
if errorlevel 1 (
  echo.
  echo Orbit needs administrator rights to install into DaVinci Resolve.
  echo Close this window, right-click install_windows.bat and choose "Run as administrator".
  echo.
  pause
  exit /b 1
)

echo.
echo === Checking what Orbit needs ===
set "NEED="

rem Premiere Pro
dir /b "%ProgramFiles%\Adobe" 2>nul | findstr /i /c:"Premiere Pro" >nul
if errorlevel 1 (
  set "NEED=1"
  echo [MISSING] Adobe Premiere Pro 26 was not found.  https://www.adobe.com/products/premiere.html
) else (
  echo [ok] Adobe Premiere Pro
)

rem DaVinci Resolve
if exist "%ProgramFiles%\Blackmagic Design\DaVinci Resolve\Resolve.exe" (
  echo [ok] DaVinci Resolve  ^(it must be the Studio version; the free version cannot run Orbit^)
) else (
  set "NEED=1"
  echo [MISSING] DaVinci Resolve Studio was not found.  https://www.blackmagicdesign.com/products/davinciresolve
)

rem Python 3, 64-bit
set "PYBITS="
for /f %%b in ('py -3 -c "import sys;print(sys.maxsize.bit_length()+1)" 2^>nul') do set "PYBITS=%%b"
if not defined PYBITS for /f %%b in ('python -c "import sys;print(sys.maxsize.bit_length()+1)" 2^>nul') do set "PYBITS=%%b"
if not defined PYBITS (
  set "NEED=1"
  echo [MISSING] Python 3 ^(64-bit^) was not found.  https://www.python.org/downloads/windows/
  echo           Tick "Add python.exe to PATH" in its installer, then restart Resolve.
) else if not "%PYBITS%"=="64" (
  set "NEED=1"
  echo [WARNING] Your Python is %PYBITS%-bit. Resolve needs 64-bit Python 3.  https://www.python.org/downloads/windows/
) else (
  echo [ok] Python 3 ^(64-bit^)
)

rem ffmpeg
where ffmpeg >nul 2>&1
if errorlevel 1 (
  set "NEED=1"
  echo [MISSING] ffmpeg was not found. Orbit needs it for clips with speed changes.
  echo           Install it with:  winget install ffmpeg
  echo           or download it from https://ffmpeg.org/download.html  ^(then set its path in Orbit's Premiere settings^)
) else (
  echo [ok] ffmpeg
)

echo.
echo === Installing Orbit ===
rem Remove the panel installed by the first build.
rmdir /S /Q "%APPDATA%\Adobe\CEP\extensions\com.colorroundtrip.panel" 2>nul
xcopy /E /I /Y "%HERE%premiere\com.orbit.panel" "%APPDATA%\Adobe\CEP\extensions\com.orbit.panel"
if errorlevel 1 goto :failed
for %%v in (11 12) do reg add "HKCU\Software\Adobe\CSXS.%%v" /v PlayerDebugMode /t REG_SZ /d 1 /f
set "DEST=%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility"
if not exist "%DEST%" mkdir "%DEST%"
del /Q "%DEST%\Color Roundtrip.py" 2>nul
copy /Y "%HERE%resolve\Orbit.py" "%DEST%\"
if errorlevel 1 goto :failed
if not exist "%APPDATA%\orbit" mkdir "%APPDATA%\orbit"
copy /Y "%HERE%resolve\banner.png" "%APPDATA%\orbit\"

echo.
if defined NEED (
  echo Orbit is installed, but something above is missing. Install it, then restart Premiere and Resolve.
) else (
  echo Done. Restart Premiere and Resolve.
)
echo   Premiere: Window ^> Extensions ^> Orbit
echo   Resolve:  Workspace ^> Scripts ^> Utility ^> Orbit
echo.
pause
exit /b 0

:failed
echo.
echo The install did not finish. Close Premiere and Resolve, then run this file as administrator again.
echo If it still fails, copy the lines above into a GitHub issue: https://github.com/impzu/orbit/issues
echo.
pause
exit /b 1
