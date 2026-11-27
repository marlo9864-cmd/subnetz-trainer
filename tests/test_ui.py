"""Offscreen-Tests der Oberfläche (ohne sichtbares Fenster).

Ausführen mit:  python tests/test_ui.py
Prüft die Punkte, die bei der Code-Prüfung aufgefallen waren: Enter nur einmal,
Aufleuchten + Zurücksetzen, abbrechbares Auto-Weiter, Prüfungsneustart, kaputte Statistikdatei.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QEventLoop, QSettings, QTimer, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import config as config_mod  # noqa: E402
import stats as stats_mod  # noqa: E402
from theme import load_fonts, theme  # noqa: E402

TMP = tempfile.mkdtemp(prefix="subnetz-tests-")
app = QApplication.instance() or QApplication(sys.argv)
load_fonts()
# echte Benutzerdaten nicht anfassen
config_mod.config._s = QSettings(os.path.join(TMP, "settings.ini"), QSettings.Format.IniFormat)
stats_mod._default_path = lambda: os.path.join(TMP, "stats.json")  # type: ignore[attr-defined]
theme.apply(True)

from ui.main_window import MainWindow  # noqa: E402


def pump(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def make_window() -> MainWindow:
    win = MainWindow()
    win.resize(1300, 850)
    win.show()
    pump(100)
    return win


def fill_correct(view) -> None:
    if view.is_choice:
        view.choice_buttons[view.task.fields[0].expected].setChecked(True)
    else:
        for fld in view.task.fields:
            view.fields[fld.key].setText(fld.expected)


def wrong_text(fld) -> str:
    """Gültig aussehende, aber falsche Eingabe für ein Textfeld."""
    from solver import check_field
    candidates = {"ip": ["1.2.3.4", "1.2.3.5"], "mask": ["255.0.0.0", "255.255.0.0"],
                  "cidr": ["/31", "/30"]}.get(fld.kind, ["7", "8"])
    return next(c for c in candidates if not check_field(fld, c))


def test_wrong_answer_can_be_corrected_and_rechecked():
    """Falsch → korrigieren → erneut prüfen → „Richtig (2. Versuch)“; die Statistik zählt den Fehlversuch."""
    config_mod.config.animations = False
    config_mod.config.auto_next = False
    config_mod.config.topic = "subnetting"
    config_mod.config.set_kinds("subnetting", ["bereich"])
    win = make_window()
    page, view = win.practice, win.practice.view
    page.new_task(animate=False)
    first, second = view.task.fields[0], view.task.fields[1]
    fill_correct(view)
    view.fields[first.key].setText(wrong_text(first))
    before = len(win.stats.attempts)
    page.on_submit()
    edit = view.fields[first.key]
    assert page._phase == "wrong" and not view.locked and not edit.isReadOnly()
    assert view.feedback_lbl.text().startswith("Leider nicht richtig."), view.feedback_lbl.text()
    assert page.btn_check.isVisible() and page.btn_check.text() == "Erneut prüfen"
    assert not page.btn_next.isVisible() and not page.btn_next.isDefault()
    assert edit.property("state") == "bad" and view.fields[second.key].property("state") == "ok"
    assert win.focusWidget() is edit and edit.selectedText() == edit.text(), "Fokus nicht auf dem falschen Feld"
    assert len(win.stats.attempts) == before + 1 and win.stats.attempts[-1]["ok"] is False
    # Korrektur tippen: ersetzt den markierten Inhalt, die rote Markierung verschwindet
    QTest.keyClicks(edit, first.expected)
    assert edit.text() == first.expected and edit.property("state") == ""
    assert view.fields[second.key].property("state") == "ok"
    # Enter prüft erneut statt weiterzuspringen
    task_before = view.task
    QTest.keyClick(edit, Qt.Key.Key_Return)
    pump(50)
    assert view.task is task_before and view.locked
    assert view.feedback_lbl.text().startswith("Richtig (2. Versuch)!"), view.feedback_lbl.text()
    assert len(win.stats.attempts) == before + 1, "zweiter Prüfversuch wurde mitgezählt"
    assert win.stats.attempts[-1]["ok"] is False
    assert page.btn_next.isVisible() and page.btn_next.isDefault()
    config_mod.config.reset_kinds("subnetting")
    win.close()


def test_unchanged_recheck_is_no_new_try():
    config_mod.config.animations = False
    config_mod.config.topic = "subnetting"
    config_mod.config.set_kinds("subnetting", ["bereich"])
    win = make_window()
    page, view = win.practice, win.practice.view
    page.new_task(animate=False)
    first = view.task.fields[0]
    fill_correct(view)
    view.fields[first.key].setText(wrong_text(first))
    page.on_submit()
    page.on_submit()  # unverändert noch einmal
    assert page._tries == 1 and view.feedback_lbl.text().startswith("Leider nicht richtig."), view.feedback_lbl.text()
    view.fields[first.key].setText(first.expected)
    page.on_submit()
    assert view.feedback_lbl.text().startswith("Richtig (2. Versuch)!"), view.feedback_lbl.text()
    config_mod.config.reset_kinds("subnetting")
    win.close()


def test_wrong_choice_marks_only_the_chosen_option():
    config_mod.config.animations = False
    config_mod.config.auto_next = False
    config_mod.config.topic = "subnetting"
    config_mod.config.set_kinds("subnetting", ["gleiches_netz"])
    win = make_window()
    page, view = win.practice, win.practice.view
    page.new_task(animate=False)
    expected = view.task.fields[0].expected
    wrong = next(v for v in view.choice_buttons if v != expected)
    view.choice_buttons[wrong].click()
    page.on_submit()
    assert page._phase == "wrong"
    assert view.choice_buttons[wrong].property("state") == "bad" and view.choice_buttons[wrong].isChecked()
    assert all(not b.property("state") for v, b in view.choice_buttons.items() if v != wrong), "richtige Option verraten"
    assert all(b.isEnabled() for b in view.choice_buttons.values())
    # andere Option wählen und erneut prüfen
    view.choice_buttons[expected].click()
    assert not view.choice_buttons[wrong].property("state")
    page.on_submit()
    assert view.locked and view.feedback_lbl.text().startswith("Richtig (2. Versuch)!"), view.feedback_lbl.text()
    # erst „Lösung zeigen“ verrät die richtige Option; die falsche Wahl bleibt rot
    page.new_task(animate=False)
    expected = view.task.fields[0].expected
    wrong = next(v for v in view.choice_buttons if v != expected)
    view.choice_buttons[wrong].click()
    page.on_submit()
    page.show_solution(reveal=True)
    assert view.choice_buttons[expected].property("state") == "ok"
    assert view.choice_buttons[wrong].property("state") == "bad"
    config_mod.config.reset_kinds("subnetting")
    win.close()


def test_history_restores_half_corrected_task():
    config_mod.config.animations = False
    config_mod.config.auto_next = False
    config_mod.config.topic = "subnetting"
    config_mod.config.set_kinds("subnetting", ["bereich"])
    win = make_window()
    page, view = win.practice, win.practice.view
    page.new_task(animate=False)
    first, second = view.task.fields[0], view.task.fields[1]
    fill_correct(view)
    view.fields[first.key].setText(wrong_text(first))
    page.on_submit()                          # falsch
    QTest.keyClicks(view.fields[first.key], "1")  # angefangene Korrektur, noch nicht geprüft
    typed = view.fields[first.key].text()
    task = view.task
    page.new_task(animate=False)              # überspringen …
    page.go_back()                            # … und zurück
    assert view.task is task and page._phase == "wrong" and not view.locked
    edit = view.fields[first.key]
    assert edit.text() == typed and edit.property("state") == "", "halbe Korrektur falsch wiederhergestellt"
    assert view.fields[second.key].property("state") == "ok"
    assert page.btn_check.isVisible() and page.btn_check.text() == "Erneut prüfen"
    assert view.feedback_lbl.text().startswith("Leider nicht richtig")
    config_mod.config.reset_kinds("subnetting")
    win.close()


def test_enter_emits_once():
    config_mod.config.animations = False
    win = make_window()
    view = win.practice.view
    # eine Aufgabe mit Eingabefeld erzwingen
    while view.is_choice:
        win.practice.new_task(animate=False)
    count = []
    view.submitted.connect(lambda: count.append(1))
    edit = next(iter(view.fields.values()))
    edit.setFocus()
    QTest.keyClick(edit, Qt.Key.Key_Return)
    pump(50)
    assert len(count) == 1, f"Enter löste {len(count)}x aus"
    # Enter auf einem Auswahl-Button (kein QLineEdit) muss genau einmal auslösen
    while not view.is_choice:
        win.practice.new_task(animate=False)
    count.clear()
    btn = view.choice_buttons["ja"]
    btn.setFocus()
    QTest.keyClick(btn, Qt.Key.Key_Return)
    pump(50)
    assert len(count) == 1, f"Enter auf Auswahl löste {len(count)}x aus"
    win.close()


def test_correct_answer_stays_visible_after_enter():
    config_mod.config.animations = True
    config_mod.config.auto_next = False
    win = make_window()
    page = win.practice
    view = page.view
    while view.is_choice:
        page.new_task(animate=False)
    task_before = view.task
    fill_correct(view)
    edit = next(iter(view.fields.values()))
    edit.setFocus()
    QTest.keyClick(edit, Qt.Key.Key_Return)
    pump(100)
    assert view.task is task_before, "Aufgabe wurde nach richtiger Antwort sofort gewechselt"
    assert view.locked and view.feedback_lbl.isVisible() and view.feedback_lbl.text().startswith("Richtig"), (view.locked, view.feedback_lbl.text())
    # Flash-Animation ganz ablaufen lassen, dann neue Aufgabe -> darf nicht RuntimeError werfen
    pump(1600)
    page.new_task(animate=False)
    view.set_task(view.task, animate=False)
    view.flash(False)
    view.reset_colors()
    view.flash(True)
    pump(1600)
    view.reset_colors()
    win.close()


def test_auto_next_timer_is_cancelled():
    config_mod.config.animations = False
    config_mod.config.auto_next = True
    win = make_window()
    page = win.practice
    view = page.view
    while view.is_choice:
        page.new_task(animate=False)
    fill_correct(view)
    page.on_submit()
    pump(50)
    page.new_task(animate=False)  # Nutzer klickt sofort „Nächste Aufgabe“
    current = view.task
    edit = next(iter(view.fields.values())) if view.fields else None
    if edit is not None:
        edit.setText("1")
    pump(1400)
    assert view.task is current, "Auto-Weiter-Timer hat die aktuelle Aufgabe ersetzt"
    config_mod.config.auto_next = False
    win.close()


def test_exam_restart_after_abort():
    config_mod.config.animations = True  # 650-ms-Verzögerung aktiv
    config_mod.config.exam_count = 5
    win = make_window()
    exam = win.exam
    win.show_page(1)
    exam.start()
    fill_correct(exam.view)
    exam.submit()          # plant _advance in 650 ms
    exam.abort()           # sofort abbrechen ...
    exam.start()           # ... und neu starten
    pump(900)
    assert exam.index == 0 and len(exam.items) == 0, f"Verspätetes _advance hat Frage 1 übersprungen (index={exam.index})"
    assert exam.progress_lbl.text().startswith("Frage 1 von")
    # Schwierigkeit zum Startzeitpunkt wird gespeichert
    exam.difficulty = "leicht"
    config_mod.config.difficulty = "schwer"
    exam.finish()
    assert win.stats.exams[-1]["diff"] == "leicht"
    config_mod.config.difficulty = "mittel"
    win.close()


def test_stats_tolerates_broken_files():
    cases = ["[]", "null", '"x"', '{"attempts": 5}', '{"attempts": [{}]}',
             '{"attempts": [{"t": "gestern", "kind": "netz", "ok": true}]}', "{ kaputt", ""]
    for i, content in enumerate(cases):
        path = os.path.join(TMP, f"broken{i}.json")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        s = stats_mod.Stats(path)
        s.totals()
        s.daily()
        s.per_kind()
        s.record_attempt("netz", True, "uebung", "mittel", 3)
        assert len(stats_mod.Stats(path).attempts) == 1
    # gültige Daten bleiben erhalten, Teilentrag wird verworfen
    path = os.path.join(TMP, "mixed.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"attempts": [
            {"t": "2026-09-21T10:00:00", "kind": "netz", "ok": True, "mode": "uebung", "diff": "mittel", "s": 4},
            {"t": "kein datum", "kind": "netz", "ok": True},
        ], "exams": [{"t": "2026-09-21T10:00:00", "score": 7, "total": 10, "s": 100, "diff": "mittel"}]}, fh)
    s = stats_mod.Stats(path)
    assert len(s.attempts) == 1 and len(s.exams) == 1


def test_stylesheet_has_no_leftover_tokens():
    import re
    for palette in (theme.palette, ):
        pass
    from theme import DARK, LIGHT
    for pal in (DARK, LIGHT):
        qss = theme.build_stylesheet(pal)
        leftovers = sorted(set(re.findall(r"@[a-z_]+", qss)))
        assert not leftovers, f"Nicht ersetzte Token: {leftovers}"


def test_solution_text_subnetting_octet():
    import random
    from generator import _make_subnetting
    from solver import solve
    rng = random.Random(21)
    found = False
    for _ in range(400):
        task = _make_subnetting("mittel", rng)
        new_prefix = int(task.fields[0].expected)
        text = solve(task).steps[2].text
        if new_prefix == 24:
            found = True
            assert "Oktett 3" in text and "um </span>" not in text and "um 256" not in text, text
    assert found


def test_topic_switch_practice_and_cheatsheet():
    config_mod.config.animations = False
    config_mod.config.topic = "subnetting"
    win = make_window()
    assert win.practice.task.topic == "subnetting"
    win.practice._topic_selected("zahlensysteme")
    pump(50)
    assert win.practice.task.topic == "zahlensysteme", win.practice.task.topic
    assert config_mod.config.topic == "zahlensysteme"
    assert win.practice.topic_switch.current() == "zahlensysteme"
    # Spickzettel folgt dem Thema, Präfix-Badge nur bei Subnetting
    win.show_page(2)
    pump(50)
    assert win.cheatsheet.stack.currentWidget() is win.cheatsheet.numbers, "Spickzettel folgt dem Thema nicht"
    assert not win.cheatsheet.current_badge.isVisible()
    # Prüfung nutzt das Thema
    win.show_page(1)
    win.exam.start()
    assert all(t.topic == "zahlensysteme" for t in win.exam.tasks), [t.topic for t in win.exam.tasks]
    win.exam.abort()
    # zurück zu Subnetting über die Einstellungen -> Übungsseite zieht nach
    win.show_page(4)
    win.settings._topic_selected("subnetting")
    win.show_page(0)
    pump(50)
    assert win.practice.task.topic == "subnetting"
    win.close()


def test_kinds_per_topic_are_independent():
    config_mod.config.topic = "zahlensysteme"
    win = make_window()
    boxes = win.settings.kind_boxes["zahlensysteme"]
    for key, box in boxes.items():
        box.setChecked(key == "dez_hex")
    pump(20)
    assert config_mod.config.kinds_for("zahlensysteme") == ["dez_hex"]
    assert len(config_mod.config.kinds_for("subnetting")) > 1  # unberührt
    for _ in range(5):
        win.practice.new_task(animate=False)
        assert win.practice.task.kind == "dez_hex"
    config_mod.config.reset_kinds("zahlensysteme")
    config_mod.config.topic = "subnetting"
    win.close()


def test_number_answers_accept_common_notations():
    config_mod.config.animations = False
    config_mod.config.topic = "zahlensysteme"
    win = make_window()
    page = win.practice
    view = page.view
    while view.task.kind != "dez_hex":
        page.new_task(animate=False)
    edit = next(iter(view.fields.values()))
    edit.setText("0x" + view.task.fields[0].expected.lower())
    page.on_submit()
    assert view.locked and view.feedback_lbl.text().startswith("Richtig"), view.feedback_lbl.text()
    config_mod.config.topic = "subnetting"
    win.close()


def test_practice_history_back_and_forward():
    config_mod.config.animations = False
    config_mod.config.topic = "subnetting"
    # nur Typen mit Eingabefeld: die erste Aufgabe muss die erste im Verlauf sein
    config_mod.config.set_kinds("subnetting", ["netz", "broadcast", "bereich"])
    win = make_window()
    page = win.practice
    view = page.view
    first = view.task
    fill_correct(view)
    page.on_submit()
    assert view.locked
    page.new_task(animate=False)          # zweite Aufgabe
    second = view.task
    assert second is not first and page.btn_back.isEnabled()
    if not view.is_choice:
        next(iter(view.fields.values())).setText("7")  # angefangene Eingabe
    page.go_back()                        # zurück zur ersten: gelöst, gesperrt, Feedback sichtbar
    assert view.task is first and view.locked and view.feedback_lbl.text().startswith("Richtig"), ("zurück", view.locked, view.feedback_lbl.text())
    assert page.btn_next.text() == "Weiter" and not page.btn_back.isEnabled()
    page.new_task(animate=False)          # „Weiter“ geht zur zweiten zurück, nicht zu einer neuen
    assert view.task is second, "Weiter ging nicht zur zweiten Aufgabe"
    if not view.is_choice:
        assert next(iter(view.fields.values())).text() == "7"
    # Statistik nicht doppelt zählen: erste Aufgabe war schon gewertet
    before = len(win.stats.attempts)
    page.go_back()
    page.on_submit()                      # gesperrt -> geht weiter statt neu zu werten
    assert len(win.stats.attempts) == before, "Statistik doppelt gezählt"
    config_mod.config.reset_kinds("subnetting")
    win.close()


def test_long_display_uses_smaller_font_and_choices_fit():
    config_mod.config.animations = False
    config_mod.config.topic = "ipv6"
    config_mod.config.set_kinds("ipv6", ["kuerzen", "typ"])
    win = MainWindow()
    win.resize(1080, 700)  # Mindestgröße
    win.show()
    pump(100)
    page = win.practice
    while page.view.task.kind != "kuerzen":
        page.new_task(animate=False)
    pump(50)
    assert len(page.view.task.display) >= 39
    assert page.view.display_lbl.font().pixelSize() < 34, page.view.display_lbl.font().pixelSize()
    assert page.scroll.horizontalScrollBar().maximum() == 0, "Inhalt breiter als das Fenster"
    while page.view.task.kind != "typ":
        page.new_task(animate=False)
    pump(50)
    # sechs Adresstypen inkl. Site-Local (veraltet) -> zwei Reihen à drei Knöpfe
    assert len(page.view.choice_buttons) == 6 and all(b.isVisible() for b in page.view.choice_buttons.values())
    assert page.scroll.horizontalScrollBar().maximum() == 0, "Auswahlknöpfe breiter als das Fenster"
    config_mod.config.reset_kinds("ipv6")
    config_mod.config.topic = "subnetting"
    win.close()


def test_no_horizontal_overflow_at_minimum_size():
    """Jede Seite muss bei 1080×700 (Mindestgröße) ohne seitlichen Überlauf passen – für jedes Thema."""
    from topics import registry
    config_mod.config.animations = False
    for topic in registry.all():
        config_mod.config.topic = topic.key
        config_mod.config.reset_kinds(topic.key)
        win = MainWindow()
        win.resize(1080, 700)
        win.show()
        pump(150)
        # Übungsseite mit jedem Aufgabentyp des Themas
        for kind in topic.kinds:
            config_mod.config.set_kinds(topic.key, [kind])
            win.practice.new_task(animate=False)
            pump(60)
            assert win.practice.scroll.horizontalScrollBar().maximum() == 0, f"Üben/{kind} läuft über"
        config_mod.config.reset_kinds(topic.key)
        for i in range(5):
            win.show_page(i)
            pump(100)
            if i == 2:
                win.cheatsheet.set_topic(topic.key, remember=False)
                pump(100)
            assert win.pages[i].scroll.horizontalScrollBar().maximum() == 0, f"Seite {i} ({topic.key}) läuft über"
        win.close()
    config_mod.config.topic = "subnetting"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            pump(20)
            print(f"OK  {name}")
    print("Alle UI-Tests bestanden.")
