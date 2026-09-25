@echo off
rem Startet den Subnetz-Trainer aus dem Quellcode (richtet bei Bedarf zuerst alles ein).
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" call setup.bat
if not exist ".venv\Scripts\pythonw.exe" exit /b 1
start "" ".venv\Scripts\pythonw.exe" main.py
