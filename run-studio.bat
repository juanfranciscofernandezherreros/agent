@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0run-studio.ps1"
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" (
    echo No se pudo iniciar Agent Studio. Revisa el mensaje anterior.
    pause
)
endlocal & exit /b %RESULT%
