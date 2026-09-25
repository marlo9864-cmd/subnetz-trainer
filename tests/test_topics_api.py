"""Erweiterbarkeit: Ein zur Laufzeit angemeldetes Mini-Thema muss ohne UI-Anpassung funktionieren.

Ausführen mit:  python tests/test_topics_api.py
Prüft genau das, was README unter „Ein neues Thema hinzufügen“ verspricht: Registry-Eintrag genügt,
beliebig viele Felder, eigener Feldtyp, Ja/Nein-Feld mit eigenem Schlüssel und eigenen Beschriftungen.
"""
from __future__ import annotations

import os
import random
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QEventLoop, QSettings, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import config as config_mod  # noqa: E402
import stats as stats_mod  # noqa: E402
import topics  # noqa: E402
from taskmodel import Field, Solution, Step, Task, placeholder_for, register_field_kind  # noqa: E402
from theme import load_fonts, theme  # noqa: E402
from topics import registry  # noqa: E402
from topics.base import Topic  # noqa: E402

TMP = tempfile.mkdtemp(prefix="subnetz-topic-tests-")
app = QApplication.instance() or QApplication(sys.argv)
load_fonts()
config_mod.config._s = QSettings(os.path.join(TMP, "settings.ini"), QSettings.Format.IniFormat)
stats_mod._default_path = lambda: os.path.join(TMP, "stats.json")  # type: ignore[attr-defined]
theme.apply(True)


def pump(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


# --- eigener Feldtyp: Wort in Kleinbuchstaben ------------------------------------------------
register_field_kind("wort", r"^[A-Za-zäöüÄÖÜß ]{0,20}$", ["netz", "host"],
                    lambda text, strict: text.strip().lower() or None)


class TestTopic(Topic):
    """Mini-Thema mit vier Feldern, einem Ja/Nein-Feld und dem eigenen Feldtyp."""

    key = "testthema"
    title = "Testthema"
    short = "Test"
    subtitle = "Nur für die Tests."
    icon = "info"
    kinds = {
        "vier": ("Vier Felder", "vier Zahlen"),
        "janein": ("Ja oder Nein", "Auswahl mit eigenem Schlüssel"),
        "wort": ("Wort", "eigener Feldtyp"),
    }
    default_kinds_by_difficulty = {d: ["vier", "janein", "wort"] for d in ("leicht", "mittel", "schwer")}
    difficulty_help = "egal"

    def make(self, kind: str, difficulty: str, rng: random.Random) -> Task:
        if kind == "vier":
            values = [rng.randint(1, 9) for _ in range(4)]
            return Task(kind=kind, difficulty=difficulty, title="Vier", question="Verdopple jede Zahl.",
                        display=" ".join(map(str, values)),
                        fields=[Field(f"f{i}", f"Zahl {i + 1}", placeholder_for("int", str(v * 2)), "int", str(v * 2))
                                for i, v in enumerate(values)],
                        hint="mal zwei", given=[("A", "1"), ("B", "2"), ("C", "3")])
        if kind == "janein":
            n = rng.randint(1, 100)
            return Task(kind=kind, difficulty=difficulty, title="Gerade?", question="Ist die Zahl gerade?",
                        display=str(n), ip=n,
                        fields=[Field("antwort", "Gerade?", "", "bool", "ja" if n % 2 == 0 else "nein",
                                      choices=[("ja", "Ja, gerade"), ("nein", "Nein, ungerade")])],
                        hint="letzte Ziffer")
        word = rng.choice(["Netz", "Host", "Maske"])
        return Task(kind=kind, difficulty=difficulty, title="Wort", question="Schreibe das Wort klein.",
                    display=word, fields=[Field("w", "Wort", placeholder_for("wort", word.lower()), "wort", word.lower())],
                    hint="klein")

    def solve(self, task: Task) -> Solution:
        answers = {f.key: f.expected for f in task.fields}
        return Solution(answers, "ok", [Step(f"Schritt {i}", "…") for i in range(1, 6)])

    def verify(self, task: Task) -> bool:
        return True


topics.TOPICS["testthema"] = TestTopic()

from ui.main_window import MainWindow  # noqa: E402


def test_registry_sets_topic_and_label():
    task = registry.generate("testthema", "leicht", ["vier"])
    assert task.topic == "testthema" and task.kind_label == "Vier Felder" and task.kind_title == "Vier Felder"
    assert registry.solve(task).answers == {f.key: f.expected for f in task.fields}
    assert task.cheatsheet_prefix == -1 and task.show_bits is False


def test_ui_handles_four_fields_and_three_given():
    config_mod.config.animations = False
    config_mod.config.topic = "testthema"
    config_mod.config.set_kinds("testthema", ["vier"])
    win = MainWindow()
    win.show()
    pump(80)
    view = win.practice.view
    assert view.task.kind == "vier"
    assert len(view.fields) == 4 and all(e.isVisible() for e in view.fields.values())
    assert sum(1 for s in view.given_slots if s[0].isVisible()) == 3
    for fld in view.task.fields:
        view.fields[fld.key].setText(fld.expected)
    win.practice.on_submit()
    assert view.locked and view.feedback_lbl.text().startswith("Richtig")
    win.close()


def test_ui_bool_with_custom_key_and_labels():
    config_mod.config.topic = "testthema"
    config_mod.config.set_kinds("testthema", ["janein"])
    win = MainWindow()
    win.show()
    pump(80)
    view = win.practice.view
    assert view.is_choice and set(view.choice_buttons) == {"ja", "nein"}
    assert view.choice_buttons["ja"].text() == "Ja, gerade"
    expected = view.task.fields[0].expected
    view.choice_buttons[expected].setChecked(True)
    assert view.answers() == {"antwort": expected}
    win.practice.on_submit()
    assert view.feedback_lbl.text().startswith("Richtig")
    win.close()


def test_ui_custom_field_kind():
    config_mod.config.topic = "testthema"
    config_mod.config.set_kinds("testthema", ["wort"])
    win = MainWindow()
    win.show()
    pump(80)
    view = win.practice.view
    edit = view.fields["w"]
    edit.setText(view.task.display.upper())  # Großschreibung wird normalisiert
    win.practice.on_submit()
    assert view.feedback_lbl.text().startswith("Richtig")
    # Prüfung und Statistik kennen das Thema ebenfalls
    win.show_page(1)
    win.exam.start()
    assert all(t.topic == "testthema" for t in win.exam.tasks)
    win.exam.finish()
    assert win.stats.exams[-1]["topic"] == "testthema"
    win.show_page(3)
    win.close()


def test_unknown_field_kind_fails_loudly():
    from solver import check_field
    try:
        check_field(Field("x", "x", "", "gibtsnicht", "1"), "1")
    except ValueError as exc:
        assert "gibtsnicht" in str(exc)
    else:
        raise AssertionError("unbekannter Feldtyp wurde stillschweigend akzeptiert")


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            pump(20)
            print(f"OK  {name}")
    print("Alle Themen-API-Tests bestanden.")
