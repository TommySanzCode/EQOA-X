@echo off
setlocal
title Frontiers Community Server
pushd "%~dp0" || exit /b 1
echo Starting the shared world. Keep this window open while people play.
echo Press Ctrl+C to save the world and stop the host.
gameserver.exe
set "rc=%ERRORLEVEL%"
popd
if not "%rc%"=="0" echo The world stopped with error %rc%. Check the messages above.
pause
exit /b %rc%
