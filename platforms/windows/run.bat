@echo off
rem ============================================================
rem  MiVibe Remote (POC_027A) - start the tray app
rem  Double-click this file to start the application.
rem  The window of the application is the tray icon; stop it from
rem  there.  This file keeps no console open.
rem
rem  NOTE: this file is intentionally ASCII-only. The console code
rem  page on this machine is CP936, and non-ASCII text breaks
rem  cmd.exe line parsing.
rem ============================================================
cd /d "%~dp0source"
start "" "%~dp0.venv\Scripts\pythonw.exe" -m standalone.web_main
exit /b 0
