"""Web-Brücke (web/py/bridge.py): Aufgaben, Lösungen und Antwortprüfung als JSON – hin und zurück.

Ausführen mit:  python tests/test_bridge.py
Braucht kein Qt: Die Brücke benutzt nur die Fachlogik (taskmodel, generator, solver, topics).
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                          # Originalmodule haben Vorrang …
sys.path.append(os.path.join(ROOT, "web", "py"))  # … die Brücke liegt bei der Web-App

import bridge  # noqa: E402
from generator import DIFFICULTIES  # noqa: E402
from topics import registry  # noqa: E402

BIG = 1 << 53


def _walk_numbers(obj):
    if isinstance(obj, bool):
        return
    if isinstance(obj, int):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _walk_numbers(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_numbers(v)


def _all_tasks(per_kind: int = 4):
    bridge.seed(4711)
    for topic in registry.all():
        for kind in topic.kinds:
            for difficulty in DIFFICULTIES:
                for _ in range(per_kind):
                    yield registry.generate_kind(topic.key, kind, difficulty)


def test_task_roundtrip_all_kinds():
    count = 0
    for task in _all_tasks():
        text = bridge.to_json(task)
        data = json.loads(text)
        assert all(abs(n) < BIG for n in _walk_numbers(data)), f"zu große Zahl im JSON von {task.kind}"
        back = bridge.task_from_json(text)
        assert back == task, f"Aufgabe {task.kind} kommt verändert zurück"
        # ein zweiter Durchlauf (wie JSON.stringify im Browser) ändert nichts
        assert bridge.task_from_json(json.dumps(data)) == task
        count += 1
    assert count == sum(len(t.kinds) for t in registry.all()) * len(DIFFICULTIES) * 4


def test_big_ints_travel_as_text():
    task = registry.generate_kind("ipv6", "kuerzen", "leicht")
    assert task.ip >= BIG
    data = json.loads(bridge.to_json(task))
    assert isinstance(data["ip"], str) and int(data["ip"]) == task.ip
    assert bridge.task_from_dict(data).ip == task.ip


def test_generate_json_shape_and_kinds_filter():
    bridge.seed(1)
    data = json.loads(bridge.generate_json("subnetting", "mittel", json.dumps(["netz"])))
    assert data["kind"] == "netz" and data["topic"] == "subnetting" and data["kind_label"] == "Netzadresse"
    assert isinstance(data["fields"], list) and data["fields"][0]["key"]
    assert isinstance(data["given"], list)
    for _ in range(20):
        data = json.loads(bridge.generate_json("zahlensysteme", "leicht", ""))
        assert data["topic"] == "zahlensysteme"
        assert data["kind"] in registry.get("zahlensysteme").default_kinds("leicht")
    data = json.loads(bridge.generate_kind_json("ipv6", "typ", "schwer"))
    assert data["kind"] == "typ" and data["fields"][0]["kind"] == "choice"
    assert data["fields"][0]["choices"][0] == ["gua", "Global Unicast"]
    # unbekannter Typ im Filter -> Standardauswahl statt Fehler
    data = json.loads(bridge.generate_json("subnetting", "leicht", json.dumps(["gibtsnicht"])))
    assert data["topic"] == "subnetting"


def test_check_json_all_kinds():
    for task in _all_tasks(per_kind=2):
        text = bridge.to_json(task)
        right = {f.key: f.expected for f in task.fields}
        result = json.loads(bridge.check_json(text, json.dumps(right)))
        assert result["ok"] is True and all(result["fields"].values()), task.kind
        wrong = {f.key: "x" for f in task.fields}
        result = json.loads(bridge.check_json(text, json.dumps(wrong)))
        assert result["ok"] is False and not any(result["fields"].values()), task.kind
        # leer / fehlend
        result = json.loads(bridge.check_json(text, "{}"))
        assert result["ok"] is False
        # nur das erste Feld falsch -> pro Feld sichtbar
        if len(task.fields) > 1:
            mixed = dict(right)
            mixed[task.fields[0].key] = ""
            result = json.loads(bridge.check_json(text, json.dumps(mixed)))
            assert result["ok"] is False
            assert result["fields"][task.fields[0].key] is False
            assert all(v for k, v in result["fields"].items() if k != task.fields[0].key)


def test_check_json_accepts_alternative_spellings():
    task = registry.generate_kind("subnetting", "maske", "leicht")
    text = bridge.to_json(task)
    key = task.fields[0].key
    # der Präfix steht in der Aufgabe -> als Antwort nicht erlaubt (strict), die Maske selbst schon
    assert json.loads(bridge.check_json(text, json.dumps({key: f"/{task.prefix}"})))["ok"] is False
    assert json.loads(bridge.check_json(text, json.dumps({key: " " + task.fields[0].expected + " "})))["ok"] is True
    task = registry.generate_kind("zahlensysteme", "dez_hex", "leicht")
    expected = task.fields[0].expected
    assert json.loads(bridge.check_json(bridge.to_json(task), json.dumps({"hex": "0x" + expected.lower()})))["ok"] is True
    task = registry.generate_kind("zahlensysteme", "dez_bin", "leicht")
    bits = task.fields[0].expected
    assert json.loads(bridge.check_json(bridge.to_json(task), json.dumps({"bin": "0b" + bits})))["ok"] is True
    assert json.loads(bridge.check_json(bridge.to_json(task), json.dumps({"bin": bits[:-1] + " " + bits[-1]})))["ok"] is True


def test_solve_json_five_steps_with_bits():
    for task in _all_tasks(per_kind=1):
        text = bridge.to_json(task)
        data = json.loads(bridge.solve_json(text))
        assert len(data["steps"]) == 5, task.kind
        assert data["answers"] == {f.key: f.expected for f in task.fields}
        assert data["summary"]
        for step in data["steps"]:
            assert step["title"] and step["text"]
            for row in step["bits"]:
                assert 0 <= row["value"] <= 0xFFFFFFFF and 0 <= row["prefix"] <= 32
        assert bridge.solution_from_dict(data) == registry.solve(task)
        assert json.loads(bridge.verify_json(text)) is True, task.kind


def test_topics_and_metadata():
    data = json.loads(bridge.topics_json())
    assert data["default_topic"] == "subnetting"
    keys = [t["key"] for t in data["topics"]]
    assert keys == registry.keys()
    for t in data["topics"]:
        topic = registry.get(t["key"])
        assert t["title"] == topic.title and t["short"] == topic.short and t["icon"] == topic.icon
        assert [k["key"] for k in t["kinds"]] == list(topic.kinds)
        assert all(k["title"] and k["desc"] and k["short"] for k in t["kinds"])
        assert set(t["default_kinds"]) == set(DIFFICULTIES)
        assert t["difficulty_help"]
    assert json.loads(bridge.difficulties_json()) == DIFFICULTIES
    kinds = json.loads(bridge.field_kinds_json())
    assert "ip" in kinds and kinds["ip"]["pattern"].startswith("^")
    assert json.loads(bridge.kind_title_json("netz")) == "Netzadresse"
    assert json.loads(bridge.kind_short_json("praefix_hosts")) == "Präfix f. Hosts"


def test_cheatsheet_data():
    data = json.loads(bridge.cheatsheet_json())
    rows = data["subnet_rows"]
    assert len(rows) == 33
    assert rows[24] == {"prefix": 24, "mask": "255.255.255.0", "wildcard": "0.0.0.255", "addresses": 256,
                        "hosts": 254, "subnets_in_24": 1, "hostbits": 8}
    assert rows[31]["hosts"] == 2 and rows[32]["hosts"] == 1 and rows[16]["subnets_in_24"] is None
    assert [r["hex"] for r in data["hex_rows"]] == list("0123456789ABCDEF")
    assert data["hex_rows"][10]["bin"] == "1010"
    assert data["octet_rows"][1] == {"ones": 2, "mask": 192, "block": 64}
    assert data["powers_of_two"][10] == 1024 and data["powers_of_sixteen"][2] == 256


def test_cheatsheet_prefix():
    task = registry.generate_kind("subnetting", "netz", "leicht")
    assert json.loads(bridge.cheatsheet_prefix_json(bridge.to_json(task))) == task.prefix
    task = registry.generate_kind("subnetting", "cidr", "leicht")
    assert json.loads(bridge.cheatsheet_prefix_json(bridge.to_json(task))) == -1
    task = registry.generate_kind("ipv6", "praefix", "leicht")
    assert json.loads(bridge.cheatsheet_prefix_json(bridge.to_json(task))) == -1


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Brücken-Tests bestanden.")
