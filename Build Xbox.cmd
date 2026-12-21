@echo off
setlocal
cd /d "%~dp0"
title EQOA-X - Build for original Xbox
where py.exe >nul 2>nul
if not errorlevel 1 (
    py -3 -B -u "xbox\from_iso.py" %*
) else (
    python -B -u "xbox\from_iso.py" %*
)
set "result=%errorlevel%"
echo.
if not "%result%"=="0" echo See BUILDING.md for the required Windows tools and supported disc.
pause
exit /b %result%
