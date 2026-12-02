@echo off
setlocal
cd /d "%~dp0"
py -3.12 -m venv .venv312
if errorlevel 1 goto failed
.venv312\Scripts\python.exe -m pip install -e .
if errorlevel 1 goto failed
.venv312\Scripts\python.exe -m unittest discover -s tests -v
if errorlevel 1 goto failed
.venv312\Scripts\python.exe test_server.py
if errorlevel 1 goto failed
.venv312\Scripts\python.exe scripts\protocol_check.py
if errorlevel 1 goto failed
echo.
echo Offline setup passed. Claude config has NOT been changed.
echo Next: .venv312\Scripts\python.exe scripts\configure_claude.py --apply
pause
exit /b 0
:failed
echo.
echo Setup or test failed. Send the exact output; config was not changed.
pause
exit /b 1
