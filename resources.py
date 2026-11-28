"""Pfad-Auflösung für Ressourcen und Datenablage – funktioniert im Quellcode und in der PyInstaller-.exe."""
from __future__ import annotations

import os
import sys

APP_NAME = "Subnetz-Trainer"
APP_ORG = "ITT-NET"
APP_VERSION = "1.2.0"

PORTABLE_MARKER = "portable.txt"   # Datei neben der App -> portabler Modus
PORTABLE_DIRNAME = "daten"          # Ordner neben der App, in dem dann alles gespeichert wird


def resource_path(*parts: str) -> str:
    """Gibt den absoluten Pfad zu einer mitgelieferten Datei zurück.

    In der mit PyInstaller gebauten .exe liegen die Dateien im temporären
    Ordner ``sys._MEIPASS``; im Quellcode relativ zu dieser Datei.
    """
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def app_dir() -> str:
    """Ordner, in dem die .exe liegt (gebaut) bzw. der Projektordner (Quellcode)."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def portable_dir() -> str | None:
    """Portabler Modus (z. B. USB-Stick oder anderer PC ohne Spuren im Benutzerprofil).

    Liegt neben der App eine Datei ``portable.txt`` oder ein Ordner ``daten``, werden
    Einstellungen (settings.ini) und Statistik (stats.json) in diesem Ordner gespeichert.
    Rückgabe: der Datenordner oder None (normaler Modus: Benutzerprofil/Registry).
    """
    base = app_dir()
    folder = os.path.join(base, PORTABLE_DIRNAME)
    if os.path.isfile(os.path.join(base, PORTABLE_MARKER)) or os.path.isdir(folder):
        try:
            os.makedirs(folder, exist_ok=True)
            return folder
        except OSError:
            return None
    return None
