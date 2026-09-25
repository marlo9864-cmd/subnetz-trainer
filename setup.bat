@echo off
rem Richtet den Subnetz-Trainer auf einem PC mit Python ein: virtuelle Umgebung + Abhaengigkeiten.
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    set "PY=py -3"
) else (
    where python >nul 2>nul || (
        echo Python wurde nicht gefunden. Bitte Python 3.10 oder neuer von https://www.python.org installieren
        echo und dabei "Add python.exe to PATH" anhaken. Danach setup.bat erneut ausfuehren.
        pause
        exit /b 1
    )
    set "PY=python"
)

if not exist ".venv\Scripts\python.exe" (
    echo Erstelle virtuelle Umgebung .venv ...
    %PY% -m venv .venv || (echo Konnte .venv nicht anlegen. & pause & exit /b 1)
)

echo Installiere Abhaengigkeiten ...
".venv\Scripts\python.exe" -m pip install --upgrade pip >nul
".venv\Scripts\python.exe" -m pip install -r requirements.txt || (echo Installation fehlgeschlagen. & pause & exit /b 1)

echo.
echo Fertig. Starten mit start.bat, .exe bauen mit build_exe.bat
pause
