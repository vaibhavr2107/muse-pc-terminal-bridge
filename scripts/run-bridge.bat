@echo off
cd /d %~dp0
start "" pyw -3 ..\src\bridge.py
if errorlevel 1 start "" pythonw ..\src\bridge.py
