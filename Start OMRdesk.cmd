@echo off
cd /d "%~dp0"
title OMRdesk
echo OMRdesk will open in your browser. Keep this window open while reviewing sheets.
python app.py --open
if errorlevel 1 pause
