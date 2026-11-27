"""Schwächen gezielt üben: Unterkategorie je Versuch, Trefferquote je Unterkategorie, Schwachstellen,
„Üben“ und „Schwächen üben“ (Statistikseite und „Aufgaben wählen“).

Ausführen mit:  python tests/test_schwaechen.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QEventLoop, QSettings, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import config as config_mod  # noqa: E402
import stats as stats_mod  # noqa: E402
from theme import load_fonts, theme  # noqa: E402

TMP = tempfile.mkdtemp(prefix="subnetz-schwaechen-")
app = QApplication.instance() or QApplication(sys.argv)
load_fonts()
config_mod.config._s = QSettings(os.path.join(TMP, "settings.ini"), QSettings.Format.IniFormat)
stats_mod._default_path = lambda: os.path.join(TMP, "stats.json")  # type: ignore[attr-defined]
theme.apply(True)

from ui.main_window import MainWindow  # noqa: E402

T = "2026-11-27T10:00:00"


def pump(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def attempt(kind: str, topic: str, ok: bool, variant: str = "") -> dict:
    entry = {"t": T, "kind": kind, "topic": topic, "ok": ok, "mode": "uebung", "diff": "mittel", "s": 4}
    if variant:
        entry["variant"] = variant
    return entry


SAMPLE = (
    [attempt("netz", "subnetting", ok, "okt3") for ok in (False, False, True, False, True, True)]
    + [attempt("netz", "subnetting", True, "okt4") for _ in range(5)]
    + [attempt("broadcast", "subnetting", ok, "okt2") for ok in (False, True, True, True, False)]
    + [attempt("cidr", "subnetting", ok) for ok in (True, False, True, True, True)]
    + [attempt("hosts", "subnetting", ok, "okt3") for ok in (False, True, True)]          # zu wenige Versuche
    + [attempt("eui64", "ipv6", ok, "linklocal") for ok in (False, False, False, True, True)]
)


def write_stats(path: str, attempts: list[dict]) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"attempts": attempts, "exams": []}, fh)


def test_variant_is_stored_and_kept():
    path = os.path.join(TMP, "variant.json")
    s = stats_mod.Stats(path)
    s.record_attempt("netz", False, "uebung", "mittel", 3, "okt3")
    s.record_attempt("cidr", True, "pruefung", "mittel")
    raw = json.load(open(path, encoding="utf-8"))["attempts"]
    assert raw[0]["variant"] == "okt3" and "variant" not in raw[1]  # optional: nur wenn vorhanden
    assert stats_mod.Stats(path).attempts[0]["variant"] == "okt3"
    # Web-Export (gleiches Format, mit Einstellungen) wird vom Desktop gelesen, Unterkategorie bleibt
    web = {"attempts": [attempt("typ", "ipv6", False, "linklocal"), {"t": T, "kind": "netz", "ok": True}],
           "exams": [], "settings": {"variants": {"ipv6": {"typ": ["linklocal"]}}, "focus": {}}}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(web, fh)
    loaded = stats_mod.Stats(path).attempts
    assert loaded[0]["variant"] == "linklocal" and loaded[1].get("variant") is None and loaded[1]["topic"] == "subnetting"


def test_per_variant_and_weaknesses():
    path = os.path.join(TMP, "weak.json")
    write_stats(path, SAMPLE)
    s = stats_mod.Stats(path)
    rows = {(r["kind"], r["variant"]): (r["ok"], r["total"]) for r in s.per_variant("subnetting")}
    assert rows[("netz", "okt3")] == (3, 6) and rows[("netz", "okt4")] == (5, 5) and rows[("cidr", "")] == (4, 5)
    weak = s.weaknesses()
    assert [(w["kind"], w["variant"]) for w in weak] == [
        ("eui64", "linklocal"), ("netz", "okt3"), ("broadcast", "okt2"), ("cidr", "")], weak
    assert all(w["total"] >= 5 for w in weak) and ("netz", "okt4") not in [(w["kind"], w["variant"]) for w in weak]
    assert [w["kind"] for w in s.weaknesses("ipv6")] == ["eui64"]
    # nur die letzten 20 Versuche zählen: frühe Fehler verschwinden
    write_stats(path, [attempt("maske", "subnetting", False, "okt2")] * 5 + [attempt("maske", "subnetting", True, "okt2")] * 20)
    assert stats_mod.Stats(path).weaknesses() == []


def test_statistics_page_practice_and_weaknesses():
    cfg = config_mod.config
    cfg.animations = False
    for topic in ("subnetting", "ipv6"):
        cfg.reset_selection(topic)
    cfg.topic = "subnetting"
    write_stats(stats_mod._default_path(), SAMPLE)
    win = MainWindow()
    win.resize(1300, 850)
    win.show()
    pump(100)
    win.show_page(3)
    pump(50)
    page = win.statistics
    assert page.weak_lay.count() == 4, page.weak_lay.count()
    # „Üben“ in der ersten Zeile (IPv6, EUI-64 · Link-Local) -> Thema, Fokus, Übungsseite
    first = page.weak_lay.itemAt(0).widget()
    btn = next(b for b in first.findChildren(type(page.btn_weak)) if b.text() == "Üben")
    btn.click()
    pump(50)
    assert win.stack.currentIndex() == 0 and cfg.topic == "ipv6"
    practice = win.practice
    assert practice.focus_chip.isVisible() and practice.focus_chip.text_lbl.text() == "Fokus: EUI-64 · Link-Local-Adresse bilden"
    assert (practice.task.kind, practice.task.variant) == ("eui64", "linklocal")
    assert practice.view.kind_badge.text() == "EUI-64 aus MAC · Link-Local-Adresse bilden"
    practice.end_focus()  # ✕
    assert not practice.focus_chip.isVisible() and cfg.variants_for("ipv6") == {}
    # „Schwächen üben“ für Subnetting: die drei schwächsten Einträge, ✕ stellt die Auswahl wieder her
    cfg.topic = "subnetting"
    win.show_page(3)
    page.btn_weak.click()
    pump(50)
    assert win.stack.currentIndex() == 0
    assert cfg.kinds_for("subnetting") == ["netz", "broadcast", "cidr"]
    assert cfg.variants_for("subnetting") == {"netz": ["okt3"], "broadcast": ["okt2"]}
    assert practice.focus_chip.text_lbl.text() == "Fokus: Schwächen (3)"
    assert "Präfixlänge" in practice.focus_chip.toolTip()
    for _ in range(10):
        practice.new_task(animate=False)
        assert (practice.task.kind, practice.task.variant) in (("netz", "okt3"), ("broadcast", "okt2")) or practice.task.kind == "cidr"
    practice.end_focus()
    assert cfg._stored_kinds("subnetting") == [] and cfg.variants_for("subnetting") == {}  # wieder Standard
    # zu wenig Daten (Zahlensysteme): Hinweis statt Auswahl
    cfg.topic = "zahlensysteme"
    win.show_page(3)
    before = cfg.kinds_for("zahlensysteme")
    page.btn_weak.click()
    assert win.stack.currentIndex() == 3 and page.weak_msg.isVisible() and "zu wenig Daten" in page.weak_msg.text()
    assert cfg.kinds_for("zahlensysteme") == before
    # Trefferquote je Unterkategorie (aktuelles Thema)
    cfg.topic = "subnetting"
    page.refresh()
    assert "IPv4-Subnetting" in page.variant_title.text() and page.variant_grid.count() == 4 * 3
    cfg.topic = "subnetting"
    win.close()


def test_picker_popup_weakness_button():
    cfg = config_mod.config
    cfg.topic = "subnetting"
    cfg.reset_selection("subnetting")
    write_stats(stats_mod._default_path(), SAMPLE)
    win = MainWindow()
    win.resize(1300, 850)
    win.show()
    pump(80)
    practice = win.practice
    practice.open_picker()
    popup = practice._picker
    popup.btn_weak.click()
    pump(30)
    assert practice._picker is None and practice.focus_chip.text_lbl.text() == "Fokus: Schwächen (3)"
    practice.end_focus()
    # Thema ohne Daten: Popup bleibt offen und zeigt den Hinweis
    cfg.topic = "zahlensysteme"
    practice.on_show()
    practice.open_picker()
    popup = practice._picker
    popup.btn_weak.click()
    assert practice._picker is popup and "zu wenig Daten" in popup.summary_lbl.text()
    popup.close()
    cfg.topic = "subnetting"
    win.close()


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            pump(10)
            print(f"OK  {name}")
    print("Alle Schwächen-Tests bestanden.")
