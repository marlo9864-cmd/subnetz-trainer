"""Kontrolle des Themas „IPv6-Grundlagen“ gegen das Modul ipaddress.

Ausführen mit:  python tests/test_ipv6.py
"""
from __future__ import annotations

import html
import ipaddress
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from solver import check_field, normalize_answer  # noqa: E402
from topics import registry  # noqa: E402
from topics.ipv6 import (  # noqa: E402
    IPv6Topic,
    TYPES,
    address_type,
    compress,
    eui64_groups,
    full_form,
    groups_to_int,
    int_to_groups,
    normalize_iid,
    normalize_ipv6,
    normalize_ipv6_full,
    normalize_ipv6_prefix,
    parse_groups,
)

TOPIC = IPv6Topic()


def plain(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<sup>(.*?)</sup>", r"^\1", text)
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def tasks(per_kind: int = 80, seed: int = 3):
    rng = random.Random(seed)
    for kind in TOPIC.kinds:
        for diff in ("leicht", "mittel", "schwer"):
            for _ in range(per_kind):
                yield registry._finish(TOPIC, TOPIC.make(kind, diff, rng))


def test_compress_and_expand_match_ipaddress():
    rng = random.Random(7)
    for _ in range(20000):
        groups = [rng.choice([0, 0, 0, rng.randint(0, 0xFFFF), rng.randint(0, 0xFFF)]) for _ in range(8)]
        addr = ipaddress.IPv6Address(groups_to_int(groups))
        assert compress(groups) == addr.compressed
        assert full_form(groups) == addr.exploded
        assert parse_groups(addr.compressed) == groups and parse_groups(addr.exploded) == groups
        assert int_to_groups(int(addr)) == groups
    # Sonderfälle aus RFC 5952
    assert compress([0x2001, 0xDB8, 0, 0, 1, 0, 0, 1]) == "2001:db8::1:0:0:1"
    assert compress([0x2001, 0xDB8, 0, 1, 1, 1, 1, 1]) == "2001:db8:0:1:1:1:1:1"
    assert compress([0] * 8) == "::" and compress([0] * 7 + [1]) == "::1"


def test_parse_rejects_invalid():
    for bad in ("1:::2", "1::2::3", "12345::", "g::1", "1:2:3:4:5:6:7:8:9", "1:2:3:4:5:6:7", ":1:2:3:4:5:6:7", ""):
        assert parse_groups(bad) is None, bad


def test_normalizers():
    assert normalize_ipv6("2001:0DB8:0000:0000:0000:0000:0000:0001") == "2001:db8::1"
    assert normalize_ipv6("2001:0db8::1", strict=True) is None      # noch nicht fertig gekürzt
    assert normalize_ipv6("2001:db8::1", strict=True) == "2001:db8::1"
    assert normalize_ipv6("2001:DB8::1", strict=True) == "2001:db8::1"  # Großschreibung egal
    assert normalize_ipv6_full("2001:0DB8:0000:0000:0000:0000:0000:0001") == "2001:0db8:0000:0000:0000:0000:0000:0001"
    assert normalize_ipv6_full("2001:db8::1") is None
    assert normalize_ipv6_prefix("2001:DB8:1:0:0:0:0:0/48") == "2001:db8:1::/48"
    assert normalize_ipv6_prefix("2001:db8:1:2:3::/48") == "2001:db8:1::/48"  # ohne strict: Hostbits werden maskiert
    assert normalize_ipv6_prefix("2001:db8:1:2:3::/48", strict=True) is None      # strict: Hostbits müssen 0 sein
    assert normalize_ipv6_prefix("2001:DB8:1::/48", strict=True) == "2001:db8:1::/48"
    assert normalize_ipv6_prefix("2001:db8::") is None
    assert normalize_iid("0000:0000:0000:0001") == "0:0:0:1" and normalize_iid("::1") == "0:0:0:1"
    assert normalize_iid("21A:2BFF:FE3C:4D5E") == "21a:2bff:fe3c:4d5e"
    assert normalize_iid("1:2:3") is None
    assert normalize_answer("choice", " GUA ") == "gua"


def test_address_types_match_ipaddress():
    rng = random.Random(5)
    for _ in range(5000):
        groups = [rng.choice([0x2001, 0x3FFF, 0xFE80, 0xFEBF, 0xFEC0, 0xFD00, 0xFC00, 0xFF02, 0, 0x1234])] + [rng.randint(0, 0xFFFF) for _ in range(7)]
        addr = ipaddress.IPv6Address(groups_to_int(groups))
        kind = address_type(groups)
        if kind == "linklocal":
            assert addr.is_link_local
        elif kind == "multicast":
            assert addr.is_multicast
        elif kind == "gua":
            assert int(addr) >> 125 == 1
        elif kind == "ula":
            assert int(addr) >> 121 == 0x7E
        elif kind == "loopback":
            assert addr.is_loopback
        elif kind == "sitelocal":
            assert addr.is_site_local
    # fec0::/10 (Site-Local, veraltet) ist ein eigener Typ mit eigener Antwortoption
    assert address_type([0] * 7 + [1]) == "loopback" and address_type([0xFEC0] + [0] * 7) == "sitelocal"
    assert address_type([0x1234] + [0] * 7) == "sonst"


def test_eui64():
    assert eui64_groups([0x00, 0x1A, 0x2B, 0x3C, 0x4D, 0x5E]) == [0x021A, 0x2BFF, 0xFE3C, 0x4D5E]
    assert eui64_groups([0x02, 0x00, 0x00, 0x00, 0x00, 0x01]) == [0x0000, 0x00FF, 0xFE00, 0x0001]


def test_generated_tasks_verified_and_solvable():
    for task in tasks():
        assert task.topic == "ipv6"
        assert TOPIC.verify(task), (task.kind, task.display, task.fields[0].expected)
        sol = TOPIC.solve(task)
        assert len(sol.steps) == 5 and sol.answers == {f.key: f.expected for f in task.fields}
        for fld in task.fields:
            assert check_field(fld, fld.expected), (task.kind, fld.expected)
            assert fld.placeholder.replace("z. B. ", "") != fld.expected
            if fld.kind == "ipv6":
                if task.kind == "kuerzen":  # ungekürzt zählt beim Kürzen nicht (sonst ist jede Schreibweise recht)
                    assert not check_field(fld, full_form(int_to_groups(task.ip)))
                assert check_field(fld, fld.expected.upper())
            if fld.kind == "ipv6_full":
                assert check_field(fld, fld.expected.upper()) and not check_field(fld, task.display)
            if fld.kind == "ipv6_prefix":
                assert check_field(fld, fld.expected.upper())
                # die angezeigte Host-Adresse mit angehängter Länge zählt NICHT als Präfix
                if task.kind == "praefix":
                    assert not check_field(fld, f"{task.display}/{task.prefix}")
        if task.kind == "praefix" and task.prefix % 16:
            step3 = plain(sol.steps[2].text)
            assert "Hex-Ziffer" in step3 and "bleiben (" in step3, step3
        if task.kind == "anzahl":
            assert "LAN oder VLAN" not in plain(sol.steps[3].text) or task.subnet_count == 64
        if task.kind == "kuerzen":
            assert task.display == full_form(int_to_groups(task.ip))
        if task.kind == "typ":
            assert set(v for v, _ in task.fields[0].choices) == set(TYPES)
        texts = "\n".join(plain(s.text) for s in sol.steps)
        assert "None" not in texts and "[:0]" not in texts
        # Hinweise verraten die Lösung nicht
        if task.kind in ("kuerzen", "ausschreiben", "praefix", "interface_id", "subnetz", "eui64"):
            assert task.fields[0].expected not in task.hint


def test_difficulty_shapes():
    rng = random.Random(11)
    for _ in range(300):
        t = TOPIC.make("kuerzen", "leicht", rng)
        assert "::" in compress(int_to_groups(t.ip))  # leicht hat immer eine kürzbare Folge
        t = TOPIC.make("praefix", "leicht", rng)
        assert t.prefix == 64
        t = TOPIC.make("anzahl", "leicht", rng)
        assert t.subnet_count == 64
        t = TOPIC.make("subnetz", "leicht", rng)
        assert 1 <= (t.subnet_index or 0) <= 15


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle IPv6-Tests bestanden.")
