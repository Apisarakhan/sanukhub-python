@echo off
chcp 65001 > nul
cd /d "%~dp0"
python -m sanuk_hub.main
if errorlevel 1 pause
