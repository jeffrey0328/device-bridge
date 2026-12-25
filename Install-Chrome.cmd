@echo off
setlocal
set "app=%~dp0WindowsVision.exe"
if not exist "%app%" set "app=%~dp0dist\runtime\WindowsVision.exe"
if not exist "%app%" (
 echo Extract the complete Device Bridge ZIP first.
 pause
 exit /b 1
)
"%app%" --install-browser chrome --guide
if errorlevel 1 (
 pause
 exit /b 1
)
pause
