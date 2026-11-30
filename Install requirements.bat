@echo off
rem Installs what Marty Saves needs (Python must already be installed, with "Add python.exe to PATH" ticked).
cd /d "%~dp0"
python -m pip install -r requirements.txt
pause
