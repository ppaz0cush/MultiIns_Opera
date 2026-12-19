@echo off
setlocal
cd /d "%~dp0"
if not exist tools\py\python.exe (
 echo Missing runtime. Run Setup.ps1 first.
 pause
 exit /b 1
)
"tools\py\python.exe" -B opera.py %*
set rc=%errorlevel%
if "%~1"=="" pause
exit /b %rc%
