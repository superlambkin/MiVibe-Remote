@echo off
rem ============================================================
rem  MiVibe Remote (POC_027A) - command launcher
rem
rem  Usage:
rem    mivibe.bat                -> start the app (tray)
rem    mivibe.bat ui             -> start the React window (tray + webview)
rem    mivibe.bat admin          -> start the app elevated (recommended)
rem    mivibe.bat minimized      -> start the app minimized to tray
rem    mivibe.bat reset          -> stop every stale MiVibe Remote process
rem    mivibe.bat settings      -> open the settings window only
rem    mivibe.bat check         -> preflight check (gadget / RC003 / ASR / config)
rem    mivibe.bat doctor        -> six item environment diagnosis
rem    mivibe.bat probe [sec]   -> HID usage probe (approve the UAC prompt)
rem    mivibe.bat diag          -> Frida injection diagnostics (run as admin)
rem    mivibe.bat bindings      -> apply the master key bindings
rem    mivibe.bat test          -> run the unit tests
rem    mivibe.bat asr           -> start MyWhisperServer (ASR backend)
rem    mivibe.bat logs          -> list the log folder
rem
rem  NOTE: this file is intentionally ASCII-only. The console code
rem  page on this machine is CP936, and non-ASCII text breaks
rem  cmd.exe line parsing.
rem ============================================================
setlocal
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"
set "PYW=%~dp0.venv\Scripts\pythonw.exe"
if not exist "%PY%" goto NOENV

if "%~1"=="" goto APP
if /i "%~1"=="app" goto APP
if /i "%~1"=="ui" goto UI
if /i "%~1"=="admin" goto ADMIN
if /i "%~1"=="reset" goto RESET
if /i "%~1"=="minimized" goto MIN
if /i "%~1"=="settings" goto SETTINGS
if /i "%~1"=="check" goto CHECK
if /i "%~1"=="doctor" goto DOCTOR
if /i "%~1"=="probe" goto PROBE
if /i "%~1"=="diag" goto DIAG
if /i "%~1"=="bindings" goto BIND
if /i "%~1"=="test" goto TEST
if /i "%~1"=="asr" goto ASR
if /i "%~1"=="logs" goto LOGS
goto USAGE

:UI
rem pythonw keeps the console window of the application away, and start
rem lets this script end so that its console closes right away.  The
rem output of the application goes to the log folder.
cd /d "%~dp0source"
start "" "%PYW%" -m standalone.web_main
goto DONE

:ADMIN
rem The HID tap injects into WUDFHost, so an elevated run avoids the
rem separate UAC prompt for the injection helper.
powershell -NoProfile -Command "Start-Process -FilePath '%PYW%' -ArgumentList '-m','standalone.xiaomi_main' -WorkingDirectory '%~dp0source' -Verb RunAs"
echo [mivibe] elevated launch requested (approve the UAC prompt)
goto DONE

:RESET
powershell -NoProfile -Command "Start-Process -FilePath 'powershell.exe' -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','%~dp0scripts\cleanup_stale_processes.ps1' -Verb RunAs -Wait"
echo [mivibe] stale process cleanup done
goto DONE

:APP
cd /d "%~dp0source"
start "" "%PYW%" -m standalone.xiaomi_main
goto DONE

:MIN
cd /d "%~dp0source"
start "" "%PYW%" -m standalone.xiaomi_main --minimized
goto DONE

:SETTINGS
cd /d "%~dp0source"
start "" "%PYW%" -m remote_bridge_hub --role xiaomi-settings
goto DONE

:CHECK
"%PY%" "%~dp0mivibe_preflight.py"
goto DONE

:DOCTOR
cd /d "%~dp0source"
"%PY%" -m standalone.mivibe_doctor %2
goto DONE

:PROBE
"%PY%" "%~dp0m0_hid_probe.py" %2
goto DONE

:DIAG
"%PY%" "%~dp0m0_inject_diag.py"
goto DONE

:BIND
"%PY%" "%~dp0apply_master_bindings.py"
goto DONE

:TEST
"%PY%" -m unittest discover -s tests -t tests
goto DONE

:ASR
if "%MIVIBE_ASR_DIR%"=="" set "MIVIBE_ASR_DIR=D:\AI-Agent\MyWhisperServer"
if not exist "%MIVIBE_ASR_DIR%\start_whisper.bat" goto NOASR
echo [mivibe] starting MyWhisperServer from %MIVIBE_ASR_DIR%
call "%MIVIBE_ASR_DIR%\start_whisper.bat"
goto DONE

:LOGS
if not exist "%APPDATA%\MiVibeRemote\logs" goto NOLOGS
dir "%APPDATA%\MiVibeRemote\logs"
goto DONE

:NOENV
echo [!] venv not found: %~dp0.venv
echo     py -3.13 -m venv .venv
echo     .venv\Scripts\python.exe -m pip install -r requirements.txt -r requirements-dev.txt
goto FAIL

:NOASR
echo [!] MyWhisperServer not found: %MIVIBE_ASR_DIR%
echo     set MIVIBE_ASR_DIR=<path to MyWhisperServer>
goto FAIL

:NOLOGS
echo [!] no log folder yet: %APPDATA%\MiVibeRemote\logs
goto DONE

:USAGE
echo [!] unknown command: %~1
echo.
echo     mivibe              start the app
echo     mivibe ui           start the React window (tray + webview)
echo     mivibe admin        start the app elevated (recommended)
echo     mivibe reset        stop every stale MiVibe Remote process
echo     mivibe minimized    start the app in the tray
echo     mivibe settings     open the settings window
echo     mivibe check        preflight check
echo     mivibe doctor       six item environment diagnosis
echo     mivibe probe        HID usage probe
echo     mivibe diag         Frida injection diagnostics
echo     mivibe bindings     apply the master key bindings
echo     mivibe test         run the unit tests
echo     mivibe asr          start MyWhisperServer
echo     mivibe logs         list the log folder
goto FAIL

:DONE
echo.
echo [mivibe] exit code %errorlevel%
exit /b %errorlevel%

:FAIL
exit /b 1
