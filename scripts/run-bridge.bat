@echo off
cd /d %~dp0
start "" /min pyw -3 ..\src\bridge.py %*
if errorlevel 1 start "" /min pythonw ..\src\bridge.py %*
