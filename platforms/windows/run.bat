@echo off
rem ============================================================
rem  MiVibe Remote (POC_027A) - resident launcher
rem  Double-click this file to start the tray app.
rem  Stop with Ctrl+C or close this window.
rem
rem  NOTE: this file is intentionally ASCII-only. The console code
rem  page on this machine is CP936, and non-ASCII text breaks
rem  cmd.exe line parsing.
rem ============================================================
cd /d "%~dp0"
call "%~dp0mivibe.bat" app
echo.
echo [MiVibe Remote] stopped. log: %APPDATA%\MiVibeRemote\logs\
pause
