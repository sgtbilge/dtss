@echo off
setlocal
set "ROOT=%~dp0.."

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "%ROOT%\dtss_app.py" %*
    goto :done
)

where python >nul 2>nul
if %errorlevel%==0 (
    python "%ROOT%\dtss_app.py" %*
    goto :done
)

echo Python 3 was not found in PATH.
echo Install Python 3 from https://www.python.org/downloads/ and try again.
pause
exit /b 1

:done
if errorlevel 1 pause
