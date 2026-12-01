"""Thema „Ports & Dienste“: Tabelle gegen eine unabhängige IANA-Liste, alle Typen × Stufen × Schwierigkeiten,
Distraktoren, Gegenstück-Stufen, Lernstand (Statistikfeld „item“), „weiter mit Stufe …“ und die
Wiederholung falsch beantworteter Einträge auf der Übungsseite.

Ausführen mit:  python tests/test_ports.py
"""
from __future__ import annotations

import json
import os
import random
import re
import sys
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.append(os.path.join(ROOT, "web", "py"))  # Brücke für den Roundtrip

from PySide6.QtCore import QEventLoop, QSettings, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import bridge  # noqa: E402
import config as config_mod  # noqa: E402
import stats as stats_mod  # noqa: E402
from generator import DIFFICULTIES  # noqa: E402
from theme import load_fonts, theme  # noqa: E402
from topics import registry  # noqa: E402
from topics.ports import ENTRY_BY_KEY, PAIRS, PORTS, SPECIAL_KEYS, port_numbers, port_range  # noqa: E402

TMP = tempfile.mkdtemp(prefix="subnetz-ports-")
app = QApplication.instance() or QApplication(sys.argv)
load_fonts()
config_mod.config._s = QSettings(os.path.join(TMP, "settings.ini"), QSettings.Format.IniFormat)
stats_mod._default_path = lambda: os.path.join(TMP, "stats.json")  # type: ignore[attr-defined]
theme.apply(True)

from ui.main_window import MainWindow  # noqa: E402
from ui.pages.practice import RETRY_GIVEN, RetryQueue  # noqa: E402

T = "2026-11-28T10:00:00"
TOPIC = registry.get("ports")

# Unabhängig getippt nach der IANA-Liste „Service Name and Transport Protocol Port Number Registry“.
# Schlüssel "port/protokoll" -> erlaubte Dienstnamen. WireGuard (51820/udp) ist nicht registriert.
IANA = {
    "443/tcp": {"https"}, "80/tcp": {"http"}, "53/tcp": {"domain"}, "53/udp": {"domain"}, "22/tcp": {"ssh"},
    "67/udp": {"bootps"}, "68/udp": {"bootpc"}, "25/tcp": {"smtp"}, "3389/tcp": {"ms-wbt-server"},
    "143/tcp": {"imap"}, "110/tcp": {"pop3"}, "21/tcp": {"ftp"}, "20/tcp": {"ftp-data"},
    "23/tcp": {"telnet"}, "587/tcp": {"submission"}, "465/tcp": {"submissions"}, "993/tcp": {"imaps"},
    "995/tcp": {"pop3s"}, "445/tcp": {"microsoft-ds"}, "123/udp": {"ntp"}, "161/udp": {"snmp"},
    "162/udp": {"snmptrap"}, "389/tcp": {"ldap"}, "69/udp": {"tftp"}, "514/udp": {"syslog"},
    "636/tcp": {"ldaps"}, "88/tcp": {"kerberos"}, "88/udp": {"kerberos"}, "137/udp": {"netbios-ns"},
    "138/udp": {"netbios-dgm"}, "139/tcp": {"netbios-ssn"}, "3306/tcp": {"mysql"}, "1433/tcp": {"ms-sql-s"},
    "5432/tcp": {"postgresql"}, "8080/tcp": {"http-alt"}, "5060/tcp": {"sip"}, "5060/udp": {"sip"},
    "5061/tcp": {"sips"}, "1812/udp": {"radius"}, "1813/udp": {"radius-acct"}, "5900/tcp": {"rfb"},
    "500/udp": {"isakmp"}, "4500/udp": {"ipsec-nat-t"}, "1194/udp": {"openvpn"}, "1701/udp": {"l2tp", "l2f"},
    "1723/tcp": {"pptp"}, "2049/tcp": {"nfs"}, "631/tcp": {"ipp"}, "9100/tcp": {"pdl-datastream"},
    "853/tcp": {"domain-s"}, "990/tcp": {"ftps"}, "989/tcp": {"ftps-data"}, "5985/tcp": {"wsman"},
    "5986/tcp": {"wsmans"},
}
IANA_EXCEPTIONS = {"wireguard"}
PROTOS = {"TCP": ["tcp"], "UDP": ["udp"], "TCP und UDP": ["tcp", "udp"]}


def pump(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def attempt(kind: str, item: str, ok: bool, variant: str = "stufe1") -> dict:
    return {"t": T, "kind": kind, "topic": "ports", "ok": ok, "mode": "uebung", "diff": "leicht", "s": 3,
            "variant": variant, "item": item}


# ---------------------------------------------------------------------------- Tabelle
def test_table_shape():
    assert len(PORTS) == 40 and [e.rank for e in PORTS] == list(range(1, 41))
    assert [e.stufe for e in PORTS] == [s for s in range(1, 5) for _ in range(10)]
    assert len(ENTRY_BY_KEY) == 40
    assert SPECIAL_KEYS == {"https", "rdp", "ldap", "openvpn", "nfs"}
    assert {p: PAIRS[p].port for p in PAIRS} == {"http": 443, "telnet": 22, "imap": 993, "pop3": 995,
                                                 "ldap": 636, "sip": 5061, "dns": 853, "ftp": 990}
    assert {p: PAIRS[p].stufe for p in PAIRS} == {"http": 1, "telnet": 2, "imap": 2, "pop3": 2,
                                                  "ldap": 3, "sip": 3, "dns": 4, "ftp": 4}
    for pair in PAIRS.values():  # Stufe des Paars = höhere Stufe der beiden Einträge
        target = next((e for e in PORTS if pair.port in port_numbers(e) and e.key != pair.plain),
                      ENTRY_BY_KEY[pair.plain])  # SIP: 5061 gehört zum selben Eintrag
        assert pair.stufe == max(ENTRY_BY_KEY[pair.plain].stufe, target.stufe), pair
    assert TOPIC.item_groups["stufe1"][:3] == ["https", "http", "dns"]


def test_iana_names_match_independent_list():
    checked = 0
    for entry in PORTS:
        for port in entry.ports:
            assert 0 <= port.number <= 65535
            if entry.key in IANA_EXCEPTIONS:
                assert port.number >= 49152 and not port.iana  # dynamischer Bereich, nicht registriert
                continue
            for proto in PROTOS[port.proto]:
                key = f"{port.number}/{proto}"
                assert key in IANA, f"{entry.service}: {key} fehlt in der IANA-Liste"
                assert port.iana in IANA[key], f"{entry.service}: {key} ist {IANA[key]}, Tabelle sagt {port.iana!r}"
                checked += 1
    assert checked >= 50
    # Verwechslungsgefahr 514: UDP Syslog, TCP wäre rsh („shell“) – nicht in der Tabelle
    assert ENTRY_BY_KEY["syslog"].ports[0].proto == "UDP"


# ---------------------------------------------------------------------------- Aufgaben
def test_all_kinds_stufen_difficulties():
    registry.rng = random.Random(2026)
    count = 0
    for kind in TOPIC.kinds:
        for variant in [""] + list(TOPIC.kind_variants(kind)):
            for difficulty in DIFFICULTIES:
                for _ in range(20):
                    task = registry.generate_kind("ports", kind, difficulty, variant)
                    assert task.topic == "ports" and task.kind == kind
                    assert len(task.fields) == 1
                    assert registry.verify(task), (kind, variant, difficulty, task)
                    sol = registry.solve(task)
                    assert len(sol.steps) == 5, (kind, len(sol.steps))
                    assert sol.answers == {f.key: f.expected for f in task.fields}
                    assert bridge.task_from_json(bridge.to_json(task)) == task
                    if kind != "port_bereich":
                        assert task.data["item"] in ENTRY_BY_KEY
                        assert task.variant in TOPIC.item_groups
                    count += 1
    assert count == sum((1 + len(TOPIC.kind_variants(k))) * len(DIFFICULTIES) * 20 for k in TOPIC.kinds)


def test_stufen_selection_and_repetition():
    registry.rng = random.Random(7)
    # ohne Vorgabe nach Schwierigkeit
    for difficulty, allowed in (("leicht", {1}), ("mittel", {1, 2}), ("schwer", {1, 2, 3, 4})):
        seen = {ENTRY_BY_KEY[registry.generate_kind("ports", "port_nummer", difficulty).data["item"]].stufe
                for _ in range(150)}
        assert seen == allowed, (difficulty, seen)
    # gewählte Stufe 3: meist Stufe 3, etwa jede vierte Aufgabe aus den Stufen darunter – sichtbar markiert
    repeats = 0
    for _ in range(400):
        task = registry.generate_kind("ports", "port_dienst", "leicht", "stufe3")
        stufe = ENTRY_BY_KEY[task.data["item"]].stufe
        assert stufe <= 3
        marked = ("Wiederholung", f"aus Stufe {stufe}") in task.given
        assert marked == (stufe < 3), task.given
        repeats += marked
    assert 50 < repeats < 160, repeats
    # Stufe 1 hat keine tieferen Stufen
    assert all(ENTRY_BY_KEY[registry.generate_kind("ports", "port_dienst", "schwer", "stufe1").data["item"]].stufe == 1
               for _ in range(100))


def test_distractors_never_share_a_port():
    registry.rng = random.Random(11)
    families = 0
    for _ in range(600):
        task = registry.generate_kind("ports", "port_dienst", "schwer")
        values = [v for v, _ in task.fields[0].choices]
        assert len(values) == 4 and task.data["item"] in values
        seen: set[int] = set()
        for v in values:
            nums = port_numbers(ENTRY_BY_KEY[v])
            assert not nums & seen, values
            seen |= nums
        entry = ENTRY_BY_KEY[task.data["item"]]
        families += sum(1 for v in values if v != entry.key and ENTRY_BY_KEY[v].family == entry.family)
    assert families > 600  # im Schnitt mehr als ein Distraktor aus derselben Familie
    # 993: IMAPS mit Mail-Distraktoren
    registry.rng = random.Random(3)
    task = TOPIC.make_item("port_dienst", "imaps", "schwer", registry.rng)
    assert all(ENTRY_BY_KEY[v].family == "mail" for v, _ in task.fields[0].choices)


def test_gegenstueck_only_for_active_stufen():
    registry.rng = random.Random(5)
    for variant, highest in (("stufe1", 1), ("stufe2", 2), ("stufe3", 3), ("stufe4", 4)):
        pairs = {registry.generate_kind("ports", "port_gegenstueck", "schwer", variant).data["pair"] for _ in range(200)}
        assert all(PAIRS[p].stufe <= highest for p in pairs), (variant, pairs)
        assert any(PAIRS[p].stufe == highest for p in pairs)
    for difficulty, highest in (("leicht", 1), ("mittel", 2), ("schwer", 4)):
        pairs = {registry.generate_kind("ports", "port_gegenstueck", difficulty).data["pair"] for _ in range(200)}
        assert all(PAIRS[p].stufe <= highest for p in pairs), (difficulty, pairs)
    # Stufe 1 hat nur ein Paar – die Frage wechselt trotzdem
    questions = {registry.generate_kind("ports", "port_gegenstueck", "leicht", "stufe1").question for _ in range(60)}
    assert len(questions) >= 2
    for seed in range(12):  # bei FTP immer „FTPS mit implizitem TLS“ nennen
        ftp = TOPIC.make_item("port_gegenstueck", "ftp", "schwer", random.Random(seed))
        assert "FTPS mit implizitem TLS" in ftp.question, ftp.question


def test_type_rules():
    registry.rng = random.Random(9)
    for _ in range(300):
        t = registry.generate_kind("ports", "port_protokoll", "schwer")
        assert t.data["item"] not in SPECIAL_KEYS
        t = registry.generate_kind("ports", "port_sicher", "schwer")
        entry = ENTRY_BY_KEY[t.data["item"]]
        assert entry.encrypted is not None
        if entry.key == "sip":
            assert t.data["port"] == 5060 and t.fields[0].expected == "klartext"
        t = registry.generate_kind("ports", "port_dienst", "schwer")
        if t.data["item"] == "syslog":
            assert "514/UDP" in t.display
    # NetBIOS je Port, Mehr-Port-Dienste nach Rolle
    rng = random.Random(1)
    netbios = {TOPIC.make_item("port_protokoll", "netbios", "schwer", rng).data["port"] for _ in range(40)}
    assert netbios == {137, 138, 139}
    dhcp = {(t.data["role"], t.fields[0].expected) for t in (TOPIC.make_item("port_nummer", "dhcp", "leicht", rng)
                                                                for _ in range(40))}
    assert dhcp == {("Server", "67"), ("Client", "68")}
    ftp = {(t.data["role"], t.fields[0].expected) for t in (TOPIC.make_item("port_nummer", "ftp", "leicht", rng)
                                                               for _ in range(40))}
    assert ("Steuerung", "21") in ftp
    # Lösungsweg nennt STARTTLS bzw. AUTH TLS
    for key in ("smtp", "imap", "pop3", "ldap"):
        assert "STARTTLS" in " ".join(s.text for s in TOPIC.solve(TOPIC.make_item("port_nummer", key, "leicht", rng)).steps)
    assert "AUTH TLS" in " ".join(s.text for s in TOPIC.solve(TOPIC.make_item("port_nummer", "ftp", "leicht", rng)).steps)
    # Sonderfall in Schritt 3
    assert "UDP" in TOPIC.solve(TOPIC.make_item("port_nummer", "https", "leicht", rng)).steps[2].text
    # Hinweis verrät die Antwort nicht
    for _ in range(200):
        t = registry.generate_kind("ports", "port_dienst", "schwer")
        assert ENTRY_BY_KEY[t.data["item"]].service not in t.hint
        t = registry.generate_kind("ports", "port_nummer", "schwer")
        assert t.fields[0].expected not in t.hint


def test_bereich_boundaries():
    assert [port_range(n)[0] for n in (0, 1023, 1024, 49151, 49152, 65535)] == [
        "system", "system", "user", "user", "dynamic", "dynamic"]
    registry.rng = random.Random(4)
    numbers = {registry.generate_kind("ports", "port_bereich", "mittel").data["port"] for _ in range(300)}
    assert {1023, 1024, 49151, 49152} <= numbers
    assert any(n not in {p.number for e in PORTS for p in e.ports} for n in numbers)


def test_make_item_and_generate_item():
    for kind in ("port_dienst", "port_nummer", "port_szenario", "port_sicher", "port_gegenstueck", "port_protokoll"):
        task = registry.generate_item("ports", kind, "imap", "leicht")
        assert task is not None and task.kind == kind and task.data["item"] == "imap" and registry.verify(task)
    assert registry.generate_item("ports", "port_protokoll", "https", "leicht") is None   # Sonderfall „*“
    assert registry.generate_item("ports", "port_sicher", "mysql", "leicht") is None       # „–“
    assert registry.generate_item("ports", "port_gegenstueck", "ssh", "leicht") is None    # kein Paar
    assert registry.generate_item("ports", "port_bereich", "ssh", "leicht") is None
    assert registry.generate_item("subnetting", "netz", "x", "leicht") is None             # Thema ohne Hook
    data = json.loads(bridge.generate_item_json("ports", "port_nummer", "dns", "leicht"))
    assert data["data"]["item"] == "dns"
    assert json.loads(bridge.generate_item_json("ports", "port_nummer", "gibtsnicht", "leicht")) is None
    meta = json.loads(bridge.topics_json())
    ports = next(t for t in meta["topics"] if t["key"] == "ports")
    assert [g["key"] for g in ports["item_groups"]] == ["stufe1", "stufe2", "stufe3", "stufe4"]
    assert all(t["item_groups"] == [] for t in meta["topics"] if t["key"] != "ports")
    sheet = json.loads(bridge.cheatsheet_json())["ports"]
    assert sum(len(s["rows"]) for s in sheet["stufen"]) == 40 and len(sheet["confusions"]) == 9


# ---------------------------------------------------------------------------- Lernstand
def test_item_field_and_mastery():
    path = os.path.join(TMP, "item.json")
    s = stats_mod.Stats(path)
    s.record_attempt("port_nummer", True, "uebung", "leicht", 2, "stufe1", "https")
    s.record_attempt("netz", True, "uebung", "mittel")
    raw = json.load(open(path, encoding="utf-8"))["attempts"]
    assert raw[0]["item"] == "https" and "item" not in raw[1]
    assert stats_mod.Stats(path).attempts[0]["item"] == "https"
    # alte Datei ohne item lädt weiter
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"attempts": [{"t": T, "kind": "port_dienst", "ok": True}], "exams": []}, fh)
    old = stats_mod.Stats(path).attempts
    assert len(old) == 1 and "item" not in old[0] and old[0]["topic"] == "ports"
    # sicher = die letzten 3 Antworten richtig
    attempts = ([attempt("port_dienst", "https", ok) for ok in (False, True, True, True)]
                + [attempt("port_nummer", "http", ok) for ok in (True, True, True, False)]
                + [attempt("port_nummer", "dns", True), attempt("port_dienst", "dns", True)])
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"attempts": attempts, "exams": []}, fh)
    s = stats_mod.Stats(path)
    assert s.mastered_items("ports") == {"https"}
    s.record_attempt("port_sicher", True, "uebung", "leicht", 1, "stufe1", "dns")
    assert s.mastered_items("ports") == {"https", "dns"}
    progress = s.item_progress("ports")
    assert [(g["group"], g["sure"], g["total"]) for g in progress][:2] == [("stufe1", 2, 10), ("stufe2", 0, 10)]
    assert stats_mod.progress_text(progress).startswith("Stufe 1: 2 von 10 sicher · Stufe 2: 0 von 10 sicher")
    assert s.item_progress("subnetting") == []


def test_stage_advice():
    full = [{"group": "stufe1", "title": "Stufe 1 – Top 10", "sure": 10, "total": 10},
            {"group": "stufe2", "title": "Stufe 2 – Platz 11–20", "sure": 3, "total": 10},
            {"group": "stufe3", "title": "Stufe 3 – Platz 21–30", "sure": 0, "total": 10},
            {"group": "stufe4", "title": "Stufe 4 – Platz 31–40", "sure": 0, "total": 10}]
    kinds = ["port_dienst", "port_nummer"]
    advice = stats_mod.stage_advice(TOPIC, full, kinds, {}, "leicht")
    assert advice["text"] == "Stufe 1 sitzt – weiter mit Stufe 2"
    assert all(advice["variants"][k] == ["stufe2"] for k in TOPIC.variants)
    assert stats_mod.stage_advice(TOPIC, full, kinds, {k: ["stufe2"] for k in kinds}, "leicht") is None
    assert stats_mod.stage_advice(TOPIC, full, kinds, {k: ["stufe3"] for k in kinds}, "leicht") is None
    first = [dict(full[0], sure=9)] + full[1:]
    assert stats_mod.stage_advice(TOPIC, first, kinds, {}, "leicht") is None

    class NoVariants:  # Thema ohne Unterkategorien: Schwierigkeit eine Stufe höher
        kinds = {"a": ("A", "")}

        @staticmethod
        def kind_variants(kind):
            return {}
    groups = [{"group": "g1", "title": "Gruppe 1", "sure": 2, "total": 2},
              {"group": "g2", "title": "Gruppe 2", "sure": 0, "total": 2}]
    assert stats_mod.stage_advice(NoVariants, groups, ["a"], {}, "leicht")["difficulty"] == "mittel"
    assert stats_mod.stage_advice(NoVariants, groups, ["a"], {}, "schwer") is None


# ---------------------------------------------------------------------------- Übungsseite
def test_retry_queue():
    q = RetryQueue(random.Random(1))
    t = registry.generate_item("ports", "port_nummer", "ssh", "leicht")
    q.note_wrong(t)
    q.note_wrong(t)  # doppelt -> nur einmal
    assert len(q.pending) == 1 and 3 <= q.pending[0]["due"] <= 5
    due_at = None
    for i in range(1, 8):
        hit = q.next_due("ports", ["port_nummer"])
        if hit:
            due_at = i
            assert hit["item"] == "ssh" and hit["kind"] == "port_nummer"
    assert due_at in (3, 4, 5)
    # Thema oder Typ nicht mehr in der Auswahl -> verworfen
    q.note_wrong(t)
    q.next_due("subnetting", ["netz"])
    assert q.pending == []


def _answer(page, value: str) -> None:
    view = page.view
    if view.is_choice:
        view.choice_buttons[value].setChecked(True)
    else:
        next(iter(view.fields.values())).setText(value)
    page.on_submit()
    pump(10)


def test_practice_repeats_wrong_items_and_shows_progress():
    cfg = config_mod.config
    cfg.animations = False
    cfg.auto_next = False
    cfg.topic = "ports"
    cfg.difficulty = "leicht"
    cfg.reset_selection("ports")
    cfg.set_kinds("ports", ["port_nummer"])
    win = MainWindow()
    win.resize(1080, 700)
    win.show()
    pump(80)
    page = win.practice
    page.retry.rng = random.Random(2)
    assert page.progress_row.isVisible() and "Stufe 1: 0 von 10 sicher" in page.progress_lbl.text()
    first = page.task
    _answer(page, "1")  # falsch
    assert page._phase == "wrong"
    attempts = win.stats.attempts
    assert attempts[-1]["item"] == first.data["item"] and attempts[-1]["ok"] is False
    found = None
    for i in range(1, 7):
        page.new_task(animate=False)
        if RETRY_GIVEN in page.task.given:
            found = i
            assert page.task.data["item"] == first.data["item"] and page.task.kind == first.kind
            break
    assert found in (3, 4, 5), found
    # Verlauf bleibt intakt: zurück zur ersten Aufgabe und wieder vor
    index = page.hist_index
    for _ in range(found):
        page.go_back()
    assert page.task is first and page._phase == "wrong"
    for _ in range(found):
        page.new_task(animate=False)
    assert page.hist_index == index and RETRY_GIVEN in page.task.given
    # Wiederholung zählt als normaler Versuch
    before = len(win.stats.attempts)
    _answer(page, page.task.fields[0].expected)
    assert len(win.stats.attempts) == before + 1 and win.stats.attempts[-1]["ok"] is True

    # Lernstand: Stufe 1 komplett sicher -> „Stufe 1 sitzt – weiter mit Stufe 2“
    for key in TOPIC.item_groups["stufe1"]:
        for _ in range(3):
            win.stats.record_attempt("port_nummer", True, "uebung", "leicht", 1, "stufe1", key)
    page.refresh_progress()
    assert "Stufe 1: 10 von 10 sicher" in page.progress_lbl.text()
    assert not page.btn_advance.isHidden() and page.btn_advance.text() == "Stufe 1 sitzt – weiter mit Stufe 2"
    page.advance_stage()
    assert cfg.variants_for("ports").get("port_nummer") == ["stufe2"]
    assert page.btn_advance.isHidden()
    stufen = {ENTRY_BY_KEY[page.task.data["item"]].stufe}
    for _ in range(20):
        page.new_task(animate=False)
        stufen.add(ENTRY_BY_KEY[page.task.data["item"]].stufe)
    assert 2 in stufen and stufen <= {1, 2}
    # Spickzettel zeigt den Lernstand je Stufe
    win.show_page(2)
    win.cheatsheet.set_topic("ports", remember=False)
    pump(50)
    badge = win.cheatsheet.ports.progress_badges["stufe1"]
    assert badge.text() == "Stufe 1: 10 von 10 sicher"
    assert win.cheatsheet.scroll.horizontalScrollBar().maximum() == 0
    # andere Themen zeigen keine Lernstand-Zeile
    win.show_page(0)
    page._topic_selected("subnetting")
    pump(30)
    assert page.progress_row.isHidden()
    cfg.reset_selection("ports")
    cfg.topic = "subnetting"
    cfg.difficulty = "mittel"
    win.close()


def test_tls_scenarios_name_the_variant():
    """Nennt ein Praxisfall das Klartext-Protokoll („POP3“), muss auch die TLS-Variante dastehen („POP3S“) –
    sonst wäre der Klartext-Port mit STARTTLS (110) genauso eine richtige Antwort."""
    by_service = {e.service: e for e in PORTS}
    checked = []
    for entry in PORTS:
        plain = by_service.get(entry.service[:-1]) if entry.encrypted and entry.service.endswith("S") else None
        if plain is None:
            continue
        checked.append(entry.key)
        if re.search(rf"\b{re.escape(plain.service)}\b", entry.scenario):
            assert entry.service in entry.scenario, f"{entry.key}: Praxisfall nennt {plain.service}, aber nicht {entry.service}"
    assert {"imaps", "pop3s", "ldaps"} <= set(checked)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Ports-Tests bestanden.")
