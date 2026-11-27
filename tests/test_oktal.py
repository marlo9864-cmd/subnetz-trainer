"""Oktalzahlen im Thema „Zahlensysteme“: dez_okt, okt_dez, bin_okt, okt_bin und Feldtyp „oct“.

Ausführen mit:  python tests/test_oktal.py
"""
from __future__ import annotations

import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.append(os.path.join(ROOT, "web", "py"))

import bridge  # noqa: E402
from solver import check_field, normalize_answer  # noqa: E402
from taskmodel import Field, Task  # noqa: E402
from topics import registry  # noqa: E402
from topics.zahlensysteme import group_bits, normalize_oct, oct_to_int, to_bin, to_oct  # noqa: E402

KINDS = ("dez_okt", "okt_dez", "bin_okt", "okt_bin")


def test_example_493():
    """493 dezimal = 755 oktal = 111 101 101 binär."""
    assert to_oct(493) == "755" and oct_to_int("755") == 493 and group_bits(to_bin(493), 3) == "111 101 101"
    topic = registry.get("zahlensysteme")
    cases = [("dez_okt", "493", Field("okt", "", "", "oct", "755")),
             ("okt_dez", "755", Field("dez", "", "", "int", "493")),
             ("bin_okt", "111101101", Field("okt", "", "", "oct", "755")),
             ("okt_bin", "755", Field("bin", "", "", "bin", "111101101"))]
    for kind, display, fld in cases:
        task = Task(kind=kind, difficulty="mittel", title="", question="", display=display, hint="", ip=493,
                    fields=[fld], topic="zahlensysteme")
        assert topic.verify(task), kind
        assert topic.solve(task).answers == {fld.key: fld.expected}, kind
    # gruppierte Binärantwort zählt auch
    assert check_field(Field("bin", "", "", "bin", "111101101"), "111 101 101")


def test_oct_field_kind():
    for text in ("755", "0o755", "0O755", "0755", " 7 5 5 "):
        assert normalize_oct(text) == "755" and normalize_answer("oct", text) == "755", text
    for bad in ("8", "79", "0x1f", "", "0o"):
        assert normalize_oct(bad) is None, bad
    assert normalize_oct("0") == "0"


def test_generated_tasks():
    topic = registry.get("zahlensysteme")
    registry.rng = random.Random(8)
    for kind in KINDS:
        assert kind in topic.default_kinds("schwer") and kind not in topic.default_kinds("mittel")
        for diff in ("leicht", "mittel", "schwer"):
            for _ in range(20):
                task = registry.generate_kind("zahlensysteme", kind, diff)
                where = f"{kind}/{diff}: {task.display}"
                assert topic.verify(task), where
                solution = topic.solve(task)
                assert len(solution.steps) == 5 and solution.answers == {f.key: f.expected for f in task.fields}, where
                fld = task.fields[0]
                assert check_field(fld, fld.expected) and fld.placeholder.replace("z. B. ", "") != fld.expected, where
                if len(fld.expected) >= 3:
                    assert fld.expected not in task.hint, where
                assert dict(task.given)["Gegeben"].startswith(("Dezimal", "Oktal", "Binär"))
                assert bridge.task_from_dict(json.loads(bridge.to_json(task))) == task, where


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Oktal-Tests bestanden.")
