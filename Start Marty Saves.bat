@echo off
rem Starts Marty Saves and opens it in the browser. Keep this window open while you use it.
cd /d "%~dp0"
python engine\main.py --open
pause
