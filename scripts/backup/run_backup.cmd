@echo off
rem Run f1_db backup from Windows Task Scheduler
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0backup_f1.ps1" >> "%~dp0..\..\docs\logs\backup_task.log" 2>&1
exit /b %errorlevel%
