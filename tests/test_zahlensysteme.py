"""Kontrolle des Themas „Zahlensysteme“ gegen Pythons eingebaute Umwandlung.

Ausführen mit:  python tests/test_zahlensysteme.py
"""
from __future__ import annotations

import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from solver import check_field, normalize_answer  # noqa: E402
from topics import registry  # noqa: E402
from topics.zahlensysteme import (  # noqa: E402
    ZahlensystemeTopic,
    bin_to_int,
    group_bits,
    hex_to_int,
    normalize_bin,
    normalize_hex,
    normalize_ipbin,
    to_bin,
    to_hex,
)

TOPIC = ZahlensystemeTopic()


def plain(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<sup>(.*?)</sup>", r"^\1", text)
    text = re.sub(r"<sub>(.*?)</sub>", r"_\1", text)
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def tasks(per_kind: int = 80, seed: int = 3):
    import random
    rng = random.Random(seed)
    for kind in TOPIC.kinds:
        for diff in ("leicht", "mittel", "schwer"):
            for _ in range(per_kind):
                yield TOPIC.make(kind, diff, rng)


def test_conversions_match_python():
    for n in list(range(0, 3000)) + [4095, 4096, 65535, 65536, 123456]:
        assert to_bin(n) == format(n, "b")
        assert to_hex(n) == format(n, "X")
        assert bin_to_int(format(n, "b")) == n
        assert hex_to_int(format(n, "x")) == n
    assert group_bits("10110110") == "1011 0110"
    assert group_bits("110") == "0110"


def test_normalize_inputs():
    assert normalize_bin("0b 1011 0110") == "10110110"
    assert normalize_bin("0000 1011") == "1011"
    assert normalize_bin("12") is None
    assert normalize_hex("0xb6") == "B6" and normalize_hex("B6h") == "B6" and normalize_hex("$00b6") == "B6"
    assert normalize_hex("G1") is None
    assert normalize_ipbin("11000000101010000000000100001010") == "11000000.10101000.00000001.00001010"
    assert normalize_ipbin("11000000.10101000.1.1010") == "11000000.10101000.00000001.00001010"
    assert normalize_ipbin("1100.1010") is None
    # über die zentrale Antwortprüfung erreichbar
    assert normalize_answer("bin", "1010") == "1010" and normalize_answer("hex", "ff") == "FF"


def test_generated_tasks_verified_and_solvable():
    for task in tasks():
        assert task.topic == "zahlensysteme" and task.kind_title == TOPIC.kinds[task.kind][0]
        assert TOPIC.verify(task), (task.kind, task.display, task.fields[0].expected)
        assert registry.verify(task)
        sol = TOPIC.solve(task)
        assert len(sol.steps) == 5
        for fld in task.fields:
            assert check_field(fld, fld.expected)
            # typische Schreibweisen werden akzeptiert
            if fld.kind == "hex":
                assert check_field(fld, "0x" + fld.expected.lower())
            if fld.kind == "bin":
                assert check_field(fld, group_bits(fld.expected))
            if fld.kind == "ipbin":
                assert check_field(fld, fld.expected.replace(".", ""))


def test_ranges_and_placeholders():
    limits = {"leicht": 255, "mittel": 4095, "schwer": 65535}
    for task in tasks(per_kind=60, seed=5):
        if task.kind not in ("ip_bin", "bin_ip"):
            assert 1 <= task.ip <= limits[task.difficulty], (task.kind, task.difficulty, task.ip)
            if task.difficulty != "leicht":
                assert task.ip > limits["leicht" if task.difficulty == "mittel" else "mittel"]
        for fld in task.fields:
            assert fld.placeholder.replace("z. B. ", "") != fld.expected
            # Hinweise nennen Stellenwerte (1, 2, 4 … 16, 256) – nur echte Antworten dürfen nicht vorkommen
            if task.kind not in ("bin_dez", "hex_dez") and len(fld.expected) >= 2:
                assert fld.expected not in task.hint, (task.kind, fld.expected, task.hint)


def test_step_texts_are_consistent():
    for task in tasks(per_kind=30, seed=8):
        sol = TOPIC.solve(task)
        texts = [plain(s.text) for s in sol.steps]
        joined = "\n".join(texts)
        expected = task.fields[0].expected
        # Das Ergebnis muss im letzten Schritt stehen
        assert expected.replace(".", "") in texts[-1].replace(" ", "").replace(".", "") or expected in texts[-1], (task.kind, texts[-1])
        assert "None" not in joined and "  " not in re.sub(r"\n", "", texts[0])
        if task.kind == "dez_bin":
            assert f"= {task.ip}." in texts[-1]  # Kontrollsumme
        if task.kind == "bin_hex":
            assert "Vierergruppen" in sol.steps[0].title and "4 Bit" in texts[0]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Zahlensystem-Tests bestanden.")
