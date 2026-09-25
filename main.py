"""Subnetz-Trainer – Startpunkt der Anwendung."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QLibraryInfo, Qt, QTranslator
from PySide6.QtGui import QFont, QGuiApplication, QIcon
from PySide6.QtWidgets import QApplication

from config import config
from resources import APP_NAME, APP_ORG, resource_path
from theme import UI_FONT, load_fonts, theme


def main() -> int:
    # High-DPI: exakte Skalierung statt Rundung, damit alles scharf bleibt
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName(APP_ORG)
    app.setStyle("Fusion")  # neutrale Basis, damit das QSS überall gleich aussieht

    # Qt-eigene Texte (Kontextmenü der Eingabefelder, Dialog-Buttons) auf Deutsch
    translator = QTranslator(app)
    for folder in (
        resource_path("assets", "translations"),
        QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath),
    ):
        if translator.load("qtbase_de", folder):
            app.installTranslator(translator)
            break

    load_fonts()
    base_font = QFont(UI_FONT)
    base_font.setPixelSize(14)
    app.setFont(base_font)

    icon_path = resource_path("assets", "icon.ico")
    if os.path.exists(icon_path):
        app.setWindowIcon(QIcon(icon_path))

    theme.apply(config.dark)

    from ui.main_window import MainWindow  # nach Theme/Fonts importieren

    window = MainWindow()
    window.show()
    code = app.exec()
    # Fenster kontrolliert abbauen, bevor der Interpreter die Qt-Objekte in
    # zufälliger Reihenfolge freigibt (vermeidet seltene Abstürze beim Beenden).
    window.close()
    window.deleteLater()
    app.processEvents()
    del window
    return code


if __name__ == "__main__":
    sys.exit(main())
