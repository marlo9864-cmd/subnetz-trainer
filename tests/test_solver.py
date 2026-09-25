"""Kontrolle der Rechenlogik gegen das ipaddress-Modul und der Lösungswegtexte.

Ausführen mit:  python -m pytest tests  oder  python tests/test_solver.py
"""
from __future__ import annotations

import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from generator import KINDS, Field, TaskGenerator  # noqa: E402
from solver import (  # noqa: E402
    check_field,
    int_to_ip,
    ip_to_int,
    mask_from_prefix,
    normalize_answer,
    prefix_from_mask,
    solve,
    verify_with_ipaddress,
)


def plain(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<sup>(.*?)</sup>", r"^\1", text)
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def all_tasks(per_kind: int = 60, seed: int = 42):
    gen = TaskGenerator(seed=seed)
    for difficulty in ("leicht", "mittel", "schwer"):
        for kind in KINDS:
            for _ in range(per_kind):
                yield gen.generate_kind(kind, difficulty)


def test_roundtrip():
    for text in ("0.0.0.0", "192.168.1.10", "255.255.255.255", "10.0.0.1"):
        assert int_to_ip(ip_to_int(text)) == text


def test_masks():
    for prefix in range(0, 33):
        mask = mask_from_prefix(prefix)
        assert prefix_from_mask(mask) == prefix
    assert int_to_ip(mask_from_prefix(26)) == "255.255.255.192"


def test_normalize():
    assert normalize_answer("ip", " 192.168.001.010 ") == "192.168.1.10"
    assert normalize_answer("cidr", "/24") == "24"
    assert normalize_answer("mask", "/25") == "255.255.255.128"
    assert normalize_answer("mask", "25") == "255.255.255.128"
    assert normalize_answer("mask", "/25", strict=True) is None  # Präfix ist bei Masken-Aufgabe die Angabe
    assert normalize_answer("mask", "255.0.255.0") is None
    assert normalize_answer("int", "65.534") == "65534"
    assert normalize_answer("bool", "JA") == "ja"
    assert normalize_answer("int", "abc") is None
    strict = Field("maske", "Subnetzmaske", "", "mask", "255.255.255.0", strict=True)
    assert not check_field(strict, "/24") and check_field(strict, "255.255.255.0")


def test_generated_tasks_against_ipaddress():
    for task in all_tasks():
        assert verify_with_ipaddress(task), f"{task.kind}/{task.difficulty}: {task.display} {[(f.key, f.expected) for f in task.fields]}"
        solution = solve(task)
        assert len(solution.steps) == 5, f"{task.kind}: {len(solution.steps)} Schritte"
        for fld in task.fields:
            assert check_field(fld, fld.expected)
            assert solution.answers[fld.key] == fld.expected


def test_placeholders_never_reveal_answer():
    for task in all_tasks(per_kind=40, seed=7):
        for fld in task.fields:
            if fld.placeholder:
                assert fld.placeholder.replace("z. B. ", "") != fld.expected, (task.kind, fld)


def test_hints_do_not_reveal_answers():
    for task in all_tasks(per_kind=40, seed=9):
        if task.kind == "subnetting":
            new_prefix = task.fields[0].expected
            assert f"/{new_prefix}" not in task.hint, task.hint
            assert task.fields[1].expected not in task.hint
        if task.kind in ("netz", "broadcast", "bereich"):
            for fld in task.fields:
                assert fld.expected not in task.hint, (task.kind, task.hint)


def test_texts_have_correct_grammar():
    bad_patterns = [
        r"\b1 Oktette\b", r"\b1 Einsen\b", r"\b1 zusätzliche Bits\b", r"= 128 = 128",
        r"Vielfaches von 256", r"Vielfache von 256", r"256 − 0 = 256", r"Oktett 5", r"Oktett 0\b",
        r"\b1 Aufgabentypen\b",
    ]
    for task in all_tasks(per_kind=40, seed=11):
        texts = [task.question, task.hint, solve(task).summary] + [plain(s.text) for s in solve(task).steps]
        for text in texts:
            for pat in bad_patterns:
                assert not re.search(pat, text), f"{task.kind}/{task.difficulty} {task.display}: {pat!r} in {text!r}"


def test_content_edge_cases():
    seen_boundary = False
    for task in all_tasks(per_kind=60, seed=13):
        if task.kind == "praefix_hosts":
            assert task.hosts_needed >= 3  # 2 Hosts wäre wegen /31 (RFC 3021) mehrdeutig
        if task.kind == "gleiches_netz":
            assert (task.ip >> 24) == (task.ip2 >> 24)  # Nachbarnetz bleibt im selben ersten Oktett
        if task.kind == "subnetting":
            new_prefix = int(task.fields[0].expected)
            text = plain(solve(task).steps[2].text)
            octet = (new_prefix - 1) // 8 + 1
            assert f"Oktett {octet}" in text, text
        if task.kind in ("netz", "broadcast") and task.prefix % 8 == 0:
            seen_boundary = True
            steps = [plain(s.text) for s in solve(task).steps]
            assert "Oktettgrenze" in steps[2] and "interessante" not in steps[2]
            assert "komplett 0" in steps[3]
    assert seen_boundary


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Tests bestanden.")
