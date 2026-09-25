"""Erzeugt Screenshots aller Seiten (offscreen) – zum Prüfen des Designs ohne Fenster.

Aufruf:  python tools/screenshots.py <ausgabeordner>
"""
from __future__ import annotations

import faulthandler
import os
import sys

faulthandler.enable()
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer, Qt  # noqa: E402
from PySide6.QtGui import QFont, QGuiApplication  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import config as config_mod  # noqa: E402
from theme import UI_FONT, load_fonts, theme  # noqa: E402


def pump(ms: int = 150) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def main() -> None:
    out = sys.argv[1] if len(sys.argv) > 1 else "screens"
    os.makedirs(out, exist_ok=True)
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    load_fonts()
    f = QFont(UI_FONT)
    f.setPixelSize(14)
    app.setFont(f)

    # Echte Benutzerdaten nicht anfassen: eigene Statistikdatei und eigene Einstellungsdatei
    import stats as stats_mod
    from PySide6.QtCore import QSettings
    stats_mod._default_path = lambda: os.path.join(out, "stats-test.json")  # type: ignore[attr-defined]
    config_mod.config._s = QSettings(os.path.join(out, "settings-test.ini"), QSettings.Format.IniFormat)

    config_mod.config.animations = False
    # definierter Ausgangszustand, unabhängig von früheren Läufen mit derselben Testdatei
    from topics import registry
    config_mod.config.topic = "subnetting"
    config_mod.config.difficulty = "mittel"
    for t in registry.all():
        config_mod.config.reset_kinds(t.key)
    theme.apply(True)
    from ui.main_window import MainWindow

    win = MainWindow()
    win.resize(1400, 900)
    win.show()
    pump(300)

    # Beispieldaten für Statistik
    import random
    rnd = random.Random(1)
    for kind in ("netz", "broadcast", "hosts", "maske", "cidr", "bereich", "gleiches_netz", "dez_bin", "hex_dez", "bin_hex", "kuerzen", "typ"):
        for _ in range(rnd.randint(4, 12)):
            win.stats.record_attempt(kind, rnd.random() < 0.7, "uebung", "mittel", rnd.uniform(5, 40))
    win.stats.record_exam(7, 10, 312, "mittel")
    win.stats.record_exam(9, 10, 280, "mittel")

    def shoot(name: str) -> None:
        pump(250)
        win.grab().save(os.path.join(out, name + ".png"))
        print("saved", name)

    for dark in (True, False):
        suffix = "dark" if dark else "light"
        theme.apply(dark)
        pump(200)
        win.show_page(0)
        shoot(f"01_ueben_{suffix}")
        # Falsche Antwort provozieren -> Lösungsweg
        view = win.practice.view
        if view.fields:
            for edit in view.fields.values():
                edit.setText("1.2.3.4" if edit.kind in ("ip", "mask") else "7")
        else:
            next(iter(view.choice_buttons.values())).setChecked(True)
        win.practice.on_submit()
        pump(300)
        win.practice.show_solution(reveal=True)
        win.practice._expand_all(True)
        shoot(f"02_ueben_loesung_{suffix}")
        win.practice.new_task(animate=False)

        win.show_page(1)
        shoot(f"03_pruefung_start_{suffix}")
        win.exam.start()
        shoot(f"04_pruefung_laufend_{suffix}")
        for _ in range(config_mod.config.exam_count):
            v = win.exam.view
            if v.fields:
                for edit in v.fields.values():
                    fld = next(f for f in v.task.fields if f.key == [k for k, e in v.fields.items() if e is edit][0])
                    edit.setText(fld.expected if rnd.random() < 0.7 else "1.1.1.1")
            else:
                next(iter(v.choice_buttons.values())).setChecked(True)
            win.exam.submit()
            pump(50)
        pump(300)
        shoot(f"05_pruefung_ergebnis_{suffix}")
        win.exam.abort()

        # Thema Zahlensysteme: Aufgabe + Spickzettel
        win.show_page(0)
        win.practice._topic_selected("zahlensysteme")
        pump(200)
        shoot(f"09_zahlen_ueben_{suffix}")
        view = win.practice.view
        for edit in view.fields.values():
            edit.setText("1")
        win.practice.on_submit()
        pump(200)
        win.practice.show_solution(reveal=True)
        win.practice._expand_all(True)
        shoot(f"10_zahlen_loesung_{suffix}")
        win.show_page(2)
        shoot(f"11_zahlen_spickzettel_{suffix}")
        # Thema IPv6
        win.show_page(0)
        win.practice._topic_selected("ipv6")
        pump(200)
        shoot(f"12_ipv6_ueben_{suffix}")
        view = win.practice.view
        if view.is_choice:
            next(iter(view.choice_buttons.values())).setChecked(True)
        else:
            for edit in view.fields.values():
                edit.setText("1")
        win.practice.on_submit()
        pump(200)
        win.practice.show_solution(reveal=True)
        win.practice._expand_all(True)
        shoot(f"13_ipv6_loesung_{suffix}")
        win.show_page(2)
        shoot(f"14_ipv6_spickzettel_{suffix}")
        win.practice._topic_selected("subnetting")
        pump(100)

        win.show_page(2)
        shoot(f"06_spickzettel_{suffix}")
        win.show_page(3)
        shoot(f"07_statistik_{suffix}")
        win.show_page(4)
        shoot(f"08_einstellungen_{suffix}")

    print("done")
    win.close()
    win.deleteLater()
    pump(50)
    del win
    app.quit()


if __name__ == "__main__":
    main()
