@echo off
rem ============================================================
rem  MyMiVibeRemote - start (or restart) the application
rem
rem  Usage:
rem    start.bat            stop the running instances and start again
rem    start.bat --no-stop  start without stopping what is running
rem
rem  NOTE: this file is intentionally ASCII-only. The console code
rem  page on this machine is CP936, and non-ASCII text breaks
rem  cmd.exe line parsing.
rem ============================================================
setlocal
cd /d "%~dp0"

set "APP_DIR=%~dp0platforms\windows"
set "LOG_DIR=%APPDATA%\MiVibeRemote\logs"

if /i not "%~1"=="--no-stop" (
  echo [MyMiVibeRemote] stopping the running instances...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%APP_DIR%\scripts\stop_stale_processes.ps1" -LogPath "%TEMP%\mivibe_stop.log" >nul 2>&1
  powershell -NoProfile -Command "$deadline=(Get-Date).AddSeconds(15); while((Get-Date) -lt $deadline){ $busy = Get-NetTCPConnection -LocalPort 47321 -State Listen -ErrorAction SilentlyContinue; if(-not $busy){ break }; Start-Sleep -Milliseconds 400 }" >nul 2>&1
  ping -n 2 127.0.0.1 >nul
)

echo [MyMiVibeRemote] starting...
powershell -NoProfile -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c','%APP_DIR%\mivibe.bat ui' -WindowStyle Hidden" >nul 2>&1

ping -n 6 127.0.0.1 >nul
if exist "%LOG_DIR%\host.log" (
  echo [MyMiVibeRemote] log: %LOG_DIR%\host.log
)
echo [MyMiVibeRemote] started. open http://127.0.0.1:47321/
exit /b 0
