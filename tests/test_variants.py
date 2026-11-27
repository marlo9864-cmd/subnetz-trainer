"""Unterkategorien und Aufgabenauswahl: Registry, Brücke, Speicher, Fokus, Auswahl-Widget, Übungsseite.

Ausführen mit:  python tests/test_variants.py
Arbeitet mit einem Testthema mit Unterkategorien (und einem Thema ohne, dessen ``make`` nur drei
Argumente kennt) – so sind die Tests unabhängig davon, welche echten Typen Unterkategorien haben.
"""
from __future__ import annotations

import json
import os
import random
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                          # Originalmodule haben Vorrang …
sys.path.append(os.path.join(ROOT, "web", "py"))  # … die Brücke liegt bei der Web-App

from PySide6.QtCore import QEventLoop, QSettings, Qt, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import bridge  # noqa: E402
import config as config_mod  # noqa: E402
import stats as stats_mod  # noqa: E402
import topics  # noqa: E402
from taskmodel import Field, Solution, Step, Task  # noqa: E402
from theme import load_fonts, theme  # noqa: E402
from topics import registry  # noqa: E402
from topics.base import Topic  # noqa: E402

TMP = tempfile.mkdtemp(prefix="subnetz-variant-tests-")
app = QApplication.instance() or QApplication(sys.argv)
load_fonts()
config_mod.config._s = QSettings(os.path.join(TMP, "settings.ini"), QSettings.Format.IniFormat)
stats_mod._default_path = lambda: os.path.join(TMP, "stats.json")  # type: ignore[attr-defined]
theme.apply(True)


def pump(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def _task(kind: str, difficulty: str, question: str, n: int, variant: str = "") -> Task:
    return Task(kind=kind, difficulty=difficulty, title=kind, question=question, display=str(n),
                fields=[Field("n", "Zahl", "", "int", str(n))], hint="Abschreiben.", variant=variant)


class VariantTopic(Topic):
    key = "variantenthema"
    title = "Variantenthema"
    short = "Varianten"
    subtitle = "Nur für die Tests."
    icon = "info"
    kinds = {
        "zahl": ("Zahl", "mit drei Unterkategorien"),
        "wort": ("Wort", "ohne Unterkategorien"),
        "eng": ("Eng", "nur zwei mögliche Aufgaben je Unterkategorie"),
    }
    short_names = {"zahl": "Zahl kurz"}
    default_kinds_by_difficulty = {d: ["zahl", "wort", "eng"] for d in ("leicht", "mittel", "schwer")}
    variants = {
        "zahl": {"klein": ("Klein", "1–9"), "mittel": ("Mittel", "10–99"), "gross": ("Groß", "100–999")},
        "eng": {"a": ("A", "nur A"), "b": ("B", "nur B")},
    }
    RANGES = {"klein": (1, 9), "mittel": (10, 99), "gross": (100, 999)}

    def make(self, kind, difficulty, rng, variant=""):
        if kind == "zahl":
            # Vorgabe hat Vorrang vor der Schwierigkeit; ohne Vorgabe: nach Schwierigkeit eingeordnet
            v = variant or {"leicht": "klein", "mittel": "mittel"}.get(difficulty) or rng.choice(list(self.RANGES))
            return _task("zahl", difficulty, "Welche Zahl?", rng.randint(*self.RANGES[v]), v)
        if kind == "eng":
            v = variant or rng.choice(["a", "b"])
            return _task("eng", difficulty, f"Variante {v.upper()}: welche Zahl?", rng.choice([1, 2]), v)
        return _task("wort", difficulty, "Welches Wort?", rng.randint(1, 10 ** 6))

    def solve(self, task):
        return Solution({"n": task.fields[0].expected}, task.fields[0].expected,
                        [Step(f"Schritt {i}", "Abschreiben.", []) for i in range(1, 6)])

    def verify(self, task):
        return task.display == task.fields[0].expected


class PlainTopic(VariantTopic):
    """Thema ohne Unterkategorien, dessen make() nur drei Argumente kennt (wie bisher)."""

    key = "ohnevarianten"
    title = "Ohne Varianten"
    short = "Ohne"
    variants = {}

    def make(self, kind, difficulty, rng):  # noqa: D102 – absichtlich ohne variant
        return _task(kind, difficulty, "Welche Zahl?", rng.randint(1, 10 ** 6))


topics.TOPICS["variantenthema"] = VariantTopic()
topics.TOPICS["ohnevarianten"] = PlainTopic()
registry.rng = random.Random(7)


# ----------------------------------------------------------------------------------- Registry
def test_requested_variant_is_used_and_labelled():
    for diff in ("leicht", "mittel", "schwer"):
        for _ in range(40):
            task = registry.generate("variantenthema", diff, ["zahl"], {"zahl": ["gross"]})
            assert task.variant == "gross" and 100 <= int(task.display) <= 999, (diff, task.display)
            assert task.variant_label == "Groß" and task.badge_text == "Zahl · Groß", task.badge_text


def test_without_choice_topic_classifies_but_badge_stays_plain():
    task = registry.generate("variantenthema", "leicht", ["zahl"])
    assert task.variant == "klein" and task.variant_label == "" and task.badge_text == "Zahl"
    # vollständige oder leere Liste heißt: alle Unterkategorien (keine Vorgabe)
    for variants in ({"zahl": []}, {"zahl": ["klein", "mittel", "gross"]}):
        task = registry.generate("variantenthema", "mittel", ["zahl"], variants)
        assert task.variant == "mittel" and task.variant_label == "", variants


def test_several_variants_are_mixed():
    seen = {registry.generate("variantenthema", "mittel", ["zahl"], {"zahl": ["klein", "gross"]}).variant
            for _ in range(60)}
    assert seen == {"klein", "gross"}, seen


def test_clean_variants_drops_invalid_entries():
    topic = topics.TOPICS["variantenthema"]
    raw = {"zahl": ["gross", "gibtsnicht", "klein"], "wort": ["x"], "unbekannt": ["a"], "eng": ["a", "b"], "x": "kaputt"}
    assert registry.clean_variants(topic, raw) == {"zahl": ["klein", "gross"]}
    assert registry.clean_variants(topic, None) == {} and registry.clean_variants(topic, "kaputt") == {}
    assert registry.selection_contains(["zahl"], {"zahl": ["klein"]}, "zahl", "klein")
    assert not registry.selection_contains(["zahl"], {"zahl": ["klein"]}, "zahl", "gross")
    assert not registry.selection_contains(["wort"], {}, "zahl", "klein")


def test_never_the_same_task_twice_in_a_row():
    last = None
    for _ in range(200):
        task = registry.generate("variantenthema", "mittel", ["eng"], {"eng": ["a"]})
        key = (task.question, task.display)
        assert key != last, f"zweimal hintereinander dieselbe Aufgabe: {key}"
        last = key


def test_topic_without_variants_keeps_three_argument_make():
    task = registry.generate("ohnevarianten", "mittel", None, {"zahl": ["gross"]})
    assert task.topic == "ohnevarianten" and task.variant == "" and task.variant_label == ""
    task = registry.generate_kind("ohnevarianten", "zahl", "mittel", "gross")
    assert task.variant == ""


# ----------------------------------------------------------------------------------- Brücke
def test_bridge_roundtrip_and_metadata():
    data = json.loads(bridge.topics_json())
    topic = next(t for t in data["topics"] if t["key"] == "variantenthema")
    zahl = next(k for k in topic["kinds"] if k["key"] == "zahl")
    assert [v["key"] for v in zahl["variants"]] == ["klein", "mittel", "gross"] and zahl["variants"][2]["title"] == "Groß"
    assert next(k for k in topic["kinds"] if k["key"] == "wort")["variants"] == []
    for _ in range(20):
        text = bridge.generate_json("variantenthema", "schwer", json.dumps(["zahl", "eng"]), json.dumps({"zahl": ["klein"], "eng": ["b"]}))
        task = bridge.task_from_json(text)
        assert task == bridge.task_from_dict(json.loads(text)) and task.variant in ("klein", "b") and task.variant_label
        assert bridge.task_from_dict(json.loads(bridge.to_json(task))) == task
    task = bridge.task_from_json(bridge.generate_kind_json("variantenthema", "zahl", "leicht", "gross"))
    assert task.variant == "gross" and int(task.display) >= 100
    # ohne Unterkategorien (alte Aufrufe mit drei Argumenten) bleibt alles wie bisher
    task = bridge.task_from_json(bridge.generate_json("variantenthema", "leicht", json.dumps(["zahl"])))
    assert task.variant == "klein" and task.variant_label == ""


# ----------------------------------------------------------------------------------- Speicher, Fokus
def test_config_variants_focus_and_old_settings():
    cfg = config_mod.config
    cfg.reset_selection("variantenthema")
    assert cfg.variants_for("variantenthema") == {} and cfg.focus_active("variantenthema") is None  # alte Einstellungen
    cfg.set_kinds("variantenthema", ["zahl", "wort"])
    cfg.set_variants("variantenthema", {"zahl": ["gross", "klein"], "wort": ["x"]})
    assert cfg.variants_for("variantenthema") == {"zahl": ["klein", "gross"]}
    # Fokus setzen, zweiter Fokus behält die Auswahl von davor, ✕ stellt sie wieder her
    cfg.set_focus("variantenthema", "eng", "b")
    assert cfg.kinds_for("variantenthema") == ["eng"] and cfg.variants_for("variantenthema") == {"eng": ["b"]}
    assert cfg.focus_active("variantenthema")["entries"] == [["eng", "b"]]
    cfg.set_focus("variantenthema", "zahl", "mittel")
    cfg.clear_focus("variantenthema")
    assert cfg.kinds_for("variantenthema") == ["zahl", "wort"]
    assert cfg.variants_for("variantenthema") == {"zahl": ["klein", "gross"]}
    assert cfg.focus_active("variantenthema") is None
    # Fokus gilt nur, solange die Auswahl darauf steht
    cfg.set_focus("variantenthema", "wort")
    assert cfg.focus_active("variantenthema") is not None
    cfg.set_kinds("variantenthema", ["wort", "zahl"])
    assert cfg.focus_active("variantenthema") is None
    # Standard ohne gespeicherte Typen: ✕ führt zurück zum Standard der Schwierigkeit
    cfg.reset_selection("variantenthema")
    cfg.set_focus("variantenthema", "zahl", "klein")
    cfg.clear_focus("variantenthema")
    assert cfg._s.value("kinds/variantenthema", None) in (None, "", [])
    assert cfg.kinds_for("variantenthema") == ["zahl", "wort", "eng"] and cfg.variants_for("variantenthema") == {}
    # kaputte Werte stören nicht
    cfg._s.setValue("variants/variantenthema", "{ kaputt")
    cfg._s.setValue("focus/variantenthema", "[1, 2]")
    assert cfg.variants_for("variantenthema") == {} and cfg.focus_for("variantenthema") is None
    cfg.reset_selection("variantenthema")


# ----------------------------------------------------------------------------------- Oberfläche
def test_kind_picker_tristate_and_minimum_one_kind():
    from ui.kind_picker import KindPicker
    cfg = config_mod.config
    cfg.reset_selection("variantenthema")
    picker = KindPicker("variantenthema")
    box = picker.boxes["zahl"]
    subs = picker.sub_boxes["zahl"]
    assert box.checkState() == Qt.CheckState.Checked and all(s.isChecked() for s in subs.values())
    assert "wort" not in picker.sub_boxes  # Typ ohne Unterkategorien: keine Unterliste
    subs["mittel"].setChecked(False)
    assert box.checkState() == Qt.CheckState.PartiallyChecked
    assert cfg.variants_for("variantenthema") == {"zahl": ["klein", "gross"]}
    assert picker.sub_panels["zahl"].isVisibleTo(picker), "Teilauswahl wird nicht aufgeklappt"
    box.click()  # teilweise -> alle
    assert box.checkState() == Qt.CheckState.Checked and cfg.variants_for("variantenthema") == {}
    for s in subs.values():
        s.setChecked(False)  # keine Unterkategorie mehr -> Typ aus
    assert box.checkState() == Qt.CheckState.Unchecked and "zahl" not in cfg.kinds_for("variantenthema")
    subs["gross"].setChecked(True)  # eine Unterkategorie an -> Typ wieder an, nur diese
    assert cfg.kinds_for("variantenthema") == ["zahl", "wort", "eng"] and cfg.variants_for("variantenthema") == {"zahl": ["gross"]}
    # mindestens ein Typ bleibt aktiv
    picker.boxes["wort"].setChecked(False)
    picker.boxes["eng"].setChecked(False)
    subs["gross"].setChecked(False)
    assert cfg.kinds_for("variantenthema") == ["zahl"] and subs["gross"].isChecked()
    assert picker.summary() == "Zahl · Groß", picker.summary()
    cfg.reset_selection("variantenthema")
    picker.sync()
    assert picker.summary() == "Alle 3 Typen"


def test_practice_focus_chip_and_picker_popup():
    from ui.main_window import MainWindow
    cfg = config_mod.config
    cfg.animations = False
    cfg.reset_selection("variantenthema")
    cfg.topic = "variantenthema"
    win = MainWindow()
    win.resize(1300, 850)
    win.show()
    pump(100)
    page = win.practice
    while page.task.kind != "zahl":
        page.new_task(animate=False)
    kind, variant = page.task.kind, page.task.variant
    assert page.selection_lbl.isVisible() and page.selection_lbl.text() == "Alle 3 Typen"
    assert page.btn_focus.isVisible() and not page.focus_chip.isVisible()
    assert page.view.kind_badge.text() == "Zahl", "ungewählte Unterkategorie darf nicht im Badge stehen"
    page.btn_focus.click()
    assert page.focus_chip.isVisible() and not page.selection_lbl.isVisible()
    assert page.focus_chip.text_lbl.text() == f"Fokus: Zahl kurz · {VariantTopic.variants['zahl'][variant][0]}"
    assert not page.btn_focus.isVisible()
    for _ in range(8):
        page.new_task(animate=False)
        assert (page.task.kind, page.task.variant) == (kind, variant)
        assert page.view.kind_badge.text() == f"Zahl · {VariantTopic.variants['zahl'][variant][0]}"
    page.focus_chip.btn_close.click()  # ✕ -> vorige Auswahl
    assert not page.focus_chip.isVisible() and cfg.kinds_for("variantenthema") == ["zahl", "wort", "eng"]
    assert cfg.variants_for("variantenthema") == {}
    # „Aufgaben wählen“: Popup und Einstellungen benutzen dieselbe Einstellung
    page.open_picker()
    popup = page._picker
    assert popup is not None and popup.isVisible()
    for other in ("wort", "eng"):
        popup.picker.boxes[other].setChecked(False)
    popup.picker.sub_boxes["zahl"]["klein"].setChecked(False)
    popup.picker.sub_boxes["zahl"]["mittel"].setChecked(False)
    assert popup.summary_lbl.text() == "Zahl · Groß"
    popup.close()
    pump(20)
    assert page._picker is None and page.selection_lbl.text() == "Zahl · Groß"
    assert page.task.kind == "zahl" and page.task.variant == "gross", "Aufgabe passt nicht zur neuen Auswahl"
    win.show_page(4)
    pump(20)
    settings_picker = win.settings.kind_pickers["variantenthema"]
    assert settings_picker.boxes["zahl"].checkState() == Qt.CheckState.PartiallyChecked
    assert win.settings.kind_boxes["variantenthema"]["wort"].checkState() == Qt.CheckState.Unchecked
    # Prüfung benutzt die Auswahl samt Unterkategorien
    win.show_page(1)
    win.exam.start()
    assert all((t.kind, t.variant) == ("zahl", "gross") for t in win.exam.tasks)
    win.exam.abort()
    # Schwierigkeit ändern setzt Auswahl und Fokus zurück
    cfg.set_focus("variantenthema", "eng", "a")
    win.show_page(4)
    win.settings.diff_combo.setCurrentIndex(0 if cfg.difficulty != "leicht" else 1)
    assert cfg.variants_for("variantenthema") == {} and cfg.focus_active("variantenthema") is None
    assert cfg.kinds_for("variantenthema") == ["zahl", "wort", "eng"]
    cfg.difficulty = "mittel"
    cfg.topic = "subnetting"
    win.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            pump(10)
            print(f"OK  {name}")
    print("Alle Unterkategorie-Tests bestanden.")
