@echo off
rem Right-click > Run as administrator (needed for the Resolve scripts folder).
set "HERE=%~dp0"
rem Remove the panel installed by the first build.
rmdir /S /Q "%APPDATA%\Adobe\CEP\extensions\com.colorroundtrip.panel" 2>nul
xcopy /E /I /Y "%HERE%premiere\com.orbit.panel" "%APPDATA%\Adobe\CEP\extensions\com.orbit.panel"
for %%v in (11 12) do reg add "HKCU\Software\Adobe\CSXS.%%v" /v PlayerDebugMode /t REG_SZ /d 1 /f
set "DEST=%PROGRAMDATA%\Blackmagic Design\DaVinci Resolve\Fusion\Scripts\Utility"
if not exist "%DEST%" mkdir "%DEST%"
del /Q "%DEST%\Color Roundtrip.py" 2>nul
copy /Y "%HERE%resolve\Orbit.py" "%DEST%\"
if not exist "%APPDATA%\orbit" mkdir "%APPDATA%\orbit"
copy /Y "%HERE%resolve\banner.png" "%APPDATA%\orbit\"
echo Done. Restart Premiere and Resolve.
pause
