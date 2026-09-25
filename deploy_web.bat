@echo off
rem Baut die Web-App (web/) neu, committet alles und pusht. GitHub Actions veroeffentlicht
rem danach automatisch auf GitHub Pages. Optional: deploy_web.bat "Meine Commit-Nachricht"
setlocal
cd /d "%~dp0"

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

%PY% tests\test_bridge.py || (echo Bruecken-Tests fehlgeschlagen - nichts veroeffentlicht. & pause & exit /b 1)
%PY% tools\build_web.py || (echo Web-Build fehlgeschlagen - nichts veroeffentlicht. & pause & exit /b 1)

git add -A
git diff --cached --quiet && (echo Nichts geaendert - nichts zu veroeffentlichen. & pause & exit /b 0)

set "MSG=%~1"
if "%MSG%"=="" set "MSG=Web-App aktualisiert"
git commit -m "%MSG%" || (pause & exit /b 1)
git push || (echo Push fehlgeschlagen. Remote eingerichtet? Siehe README, Abschnitt "GitHub". & pause & exit /b 1)

echo.
echo Fertig. GitHub Actions baut und veroeffentlicht die Web-App in wenigen Minuten
echo (Reiter "Actions" im Repository zeigt den Fortschritt).
pause
