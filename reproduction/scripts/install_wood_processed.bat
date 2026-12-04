@echo off
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File "%~dp0install_wood_processed.ps1"
if errorlevel 1 pause
