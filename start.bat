@echo off
rem ============================================================
rem  MyMiVibeRemote - start (or restart) the application
rem
rem  Usage:
rem    start.bat            choose a profile, stop the running instances, start
rem    start.bat --no-stop  start without stopping what is running
rem    start.bat --profile <id>  start with that profile
rem
rem  NOTE: this file is intentionally ASCII-only. The console code
rem  page on this machine is CP936, and non-ASCII text breaks
rem  cmd.exe line parsing.
rem ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"

set "APP_DIR=%~dp0platforms\windows"
set "LOG_DIR=%APPDATA%\MiVibeRemote\logs"
set "KEYS_FILE=%APPDATA%\MiVibeRemote\xiaomi_keys.json"
set "PROFILE="
set "SKIP_STOP=0"

:parse
if "%~1"=="" goto parsed
if /i "%~1"=="--no-stop" (
  set "SKIP_STOP=1"
  shift
  goto parse
)
if /i "%~1"=="--profile" (
  set "PROFILE=%~2"
  shift
  shift
  goto parse
)
goto parsed

:parsed
if "%PROFILE%"=="" call :choose_profile
if not "%PROFILE%"=="" echo [MyMiVibeRemote] profile: %PROFILE%

if "%SKIP_STOP%"=="0" (
  echo [MyMiVibeRemote] stopping the running instances...
  powershell -NoProfile -ExecutionPolicy Bypass -File "%APP_DIR%\scripts\stop_stale_processes.ps1" -LogPath "%TEMP%\mivibe_stop.log" >nul 2>&1
  powershell -NoProfile -Command "$deadline=(Get-Date).AddSeconds(15); while((Get-Date) -lt $deadline){ $busy = Get-NetUDPEndpoint -LocalPort 31690 -ErrorAction SilentlyContinue; if(-not $busy){ break }; Start-Sleep -Milliseconds 400 }" >nul 2>&1
  ping -n 2 127.0.0.1 >nul
)

echo [MyMiVibeRemote] starting...
rem pythonw keeps the console window of the application away.  Its
rem output goes to the log folder of the application.
powershell -NoProfile -Command "$env:MIVIBE_STARTUP_PROFILE='%PROFILE%'; Start-Process -FilePath '%APP_DIR%\.venv\Scripts\pythonw.exe' -ArgumentList '-m','standalone.web_main' -WorkingDirectory '%APP_DIR%\source'" >nul 2>&1

ping -n 6 127.0.0.1 >nul
set "URL_FILE=%APPDATA%\MiVibeRemote\ui_url.txt"
set "UI_URL=http://127.0.0.1:47321/"
if exist "%URL_FILE%" set /p "UI_URL=" < "%URL_FILE%"
if exist "%LOG_DIR%\host.log" (
  echo [MyMiVibeRemote] log: %LOG_DIR%\host.log
)
echo [MyMiVibeRemote] started. open %UI_URL%
exit /b 0

rem ------------------------------------------------------------------
rem  List the profiles and let the user pick one.
rem ------------------------------------------------------------------
:choose_profile
set "CHOICE_FILE=%TEMP%\mivibe_profile.txt"
if exist "%CHOICE_FILE%" del /q "%CHOICE_FILE%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%APP_DIR%\scripts\choose_profile.ps1" -OutFile "%CHOICE_FILE%"
set "PROFILE="
if exist "%CHOICE_FILE%" set /p "PROFILE=" < "%CHOICE_FILE%"
exit /b 0

:no_profiles
echo [MyMiVibeRemote] no profiles found, starting with the default.
exit /b 0
