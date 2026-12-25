@echo off
cd /d %~dp0
echo Installing Muse PC Terminal Bridge to D:\Muse\projects\muse-pc-terminal-bridge
py -3 installer\install.py --startup
if errorlevel 1 python installer\install.py --startup
echo.
pause
