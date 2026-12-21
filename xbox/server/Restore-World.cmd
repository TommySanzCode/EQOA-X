@echo off
setlocal
title Frontiers World Restore
if "%~1"=="" (
  echo Drag a private backup ZIP onto this file in a new, unstarted host folder.
  pause
  exit /b 1
)
set "archive=%~f1"
pushd "%~dp0" || exit /b 1
gameserver.exe -restore "%archive%"
set "rc=%ERRORLEVEL%"
popd
pause
exit /b %rc%
