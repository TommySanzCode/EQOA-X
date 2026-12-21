@echo off
setlocal
title Frontiers Private World Backup
pushd "%~dp0" || exit /b 1
gameserver.exe -backup
set "rc=%ERRORLEVEL%"
popd
pause
exit /b %rc%
