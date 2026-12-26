@echo off
rem ============================================================
rem  MiVibe Remote (POC_027A) - repository root launcher
rem
rem  Usage:
rem    run.bat                 -> start the app (tray)
rem    run.bat <command>       -> same commands as platforms\windows\mivibe.bat
rem
rem  NOTE: this file is intentionally ASCII-only. The console code
rem  page on this machine is CP936, and non-ASCII text breaks
rem  cmd.exe line parsing.
rem ============================================================
cd /d "%~dp0"
call "%~dp0platforms\windows\mivibe.bat" %*
exit /b %errorlevel%
