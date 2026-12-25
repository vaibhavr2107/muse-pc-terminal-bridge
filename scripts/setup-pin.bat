@echo off
cd /d %~dp0
echo Muse PC Terminal Bridge - one-time PIN setup
echo Choose a PIN only you know. Muse must not know it.
echo You will type this PIN in the app to authorize Muse.
echo.
py -3 ..\src\bridge.py set-pin
if errorlevel 1 python ..\src\bridge.py set-pin
echo.
pause
