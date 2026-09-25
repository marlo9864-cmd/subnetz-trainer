@echo off
rem Baut dist\SubnetzTrainer.exe und die Weitergabe-Pakete (ZIP) aus dem Quellcode.
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" call setup.bat
if not exist ".venv\Scripts\python.exe" exit /b 1
".venv\Scripts\python.exe" tools\make_release.py --build || (echo Bauen fehlgeschlagen. & pause & exit /b 1)
echo.
echo Fertig: Ordner dist\
pause
