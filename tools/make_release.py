"""Erzeugt fertige Pakete zum Weitergeben (Ordner dist/):

  SubnetzTrainer-<Version>-Windows.zip     .exe + Anleitung – für Nutzer ohne Python
  SubnetzTrainer-<Version>-Quellcode.zip   kompletter Quellcode + Start-Skripte – zum Weiterentwickeln

Aufruf (nach dem Bauen der .exe mit PyInstaller):  python tools/make_release.py
Mit --build wird die .exe vorher gebaut.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from resources import APP_VERSION  # noqa: E402

EXE = os.path.join(ROOT, "dist", "SubnetzTrainer.exe")
EXCLUDE_DIRS = {"dist", "build", "__pycache__", ".venv", "venv", "screens", ".git", ".claude", ".pytest_cache"}
# die Pyodide-Laufzeit (13 MB) laedt tools/build_web.py bei Bedarf neu herunter
EXCLUDE_PATHS = {os.path.join("web", "vendor")}
EXCLUDE_FILES = {".gitignore"}

ANLEITUNG = f"""Subnetz-Trainer {APP_VERSION} – Anleitung
=====================================

Starten
-------
SubnetzTrainer.exe doppelklicken. Es muss nichts installiert werden (kein Python, keine
weiteren Programme). Der erste Start dauert einige Sekunden, weil sich die Datei entpackt.

Meldet Windows SmartScreen „Der Computer wurde geschützt“: auf „Weitere Informationen“
und dann „Trotzdem ausführen“ klicken. Das erscheint bei unsignierten Programmen immer.

Portabler Modus (USB-Stick, fremder PC)
---------------------------------------
Normalerweise speichert das Programm Einstellungen und Statistik im Benutzerprofil des PCs.
Soll alles beim Programm bleiben (z. B. auf einem USB-Stick, damit der Lernfortschritt
mitwandert), lege eine leere Datei namens

    portable.txt

in denselben Ordner wie SubnetzTrainer.exe. Beim nächsten Start wird der Ordner „daten“
angelegt, in dem settings.ini und stats.json liegen. Unter Einstellungen → Daten zeigt
das Programm an, welcher Modus aktiv ist.

Themen
------
IPv4-Subnetting, Zahlensysteme (Binär/Dezimal/Hex) und IPv6-Grundlagen. Thema und
Aufgabentypen wählst du auf der Übungsseite bzw. unter Einstellungen.

Tastatur
--------
Enter = prüfen / weiter · Tab = nächstes Feld · H = Hinweis · Alt+Pfeil links/rechts =
Aufgabe zurück/vor · Strg+1…5 = Seite · Strg+D = dunkel/hell

Voraussetzungen
---------------
Windows 10 oder 11 (64 Bit). Bildschirm mindestens 1080 × 700 Pixel.
"""


def build_exe() -> None:
    print("Baue .exe mit PyInstaller …")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "SubnetzTrainer.spec"],
                   cwd=ROOT, check=True)


def zip_windows() -> str:
    if not os.path.exists(EXE):
        raise SystemExit("dist/SubnetzTrainer.exe fehlt – erst bauen (python tools/make_release.py --build).")
    target = os.path.join(ROOT, "dist", f"SubnetzTrainer-{APP_VERSION}-Windows.zip")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(EXE, "SubnetzTrainer/SubnetzTrainer.exe")
        zf.writestr("SubnetzTrainer/ANLEITUNG.txt", ANLEITUNG)
        for name in ("LICENSE-Inter.txt", "LICENSE-JetBrainsMono.txt"):
            zf.write(os.path.join(ROOT, "assets", "fonts", name), f"SubnetzTrainer/Lizenzen/{name}")
    return target


def zip_source() -> str:
    target = os.path.join(ROOT, "dist", f"SubnetzTrainer-{APP_VERSION}-Quellcode.zip")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        for folder, dirs, files in os.walk(ROOT):
            rel_folder = os.path.relpath(folder, ROOT)
            dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS
                       and os.path.normpath(os.path.join(rel_folder, d)) not in EXCLUDE_PATHS]
            for file in files:
                if file in EXCLUDE_FILES or file.endswith((".pyc", ".zip")):
                    continue
                full = os.path.join(folder, file)
                rel = os.path.relpath(full, ROOT)
                zf.write(full, os.path.join("SubnetzTrainer-Quellcode", rel))
    return target


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", action="store_true", help="vorher die .exe bauen")
    args = ap.parse_args()
    if args.build:
        build_exe()
    os.makedirs(os.path.join(ROOT, "dist"), exist_ok=True)
    for path in (zip_windows(), zip_source()):
        size = os.path.getsize(path) / 1024 / 1024
        print(f"erzeugt: {os.path.relpath(path, ROOT)}  ({size:.1f} MB)")


if __name__ == "__main__":
    main()
