@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 recap.py %* & goto end)
python --version >nul 2>nul && (python recap.py %* & goto end)
echo FL Recap needs Python. Get it from https://www.python.org/downloads/ and run this again.
:end
if errorlevel 1 pause
