"""Unterkategorien der echten Themen: jede Kombination aus Typ × Unterkategorie × Schwierigkeit.

Ausführen mit:  python tests/test_unterkategorien.py
Je Kombination 20 Aufgaben: verify() wahr, solve().answers gleich den erwarteten Antworten, genau
5 Schritte, Brücken-Roundtrip (JSON hin und zurück ergibt dieselbe Aufgabe) und die Eigenschaft, die
die Unterkategorie verspricht. Dazu die Beispiele aus der Aufgabenstellung.
"""
from __future__ import annotations

import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)                          # Originalmodule haben Vorrang …
sys.path.append(os.path.join(ROOT, "web", "py"))  # … die Brücke liegt bei der Web-App

import bridge  # noqa: E402
import generator  # noqa: E402
import solver  # noqa: E402
from solver import check_field, ip_to_int  # noqa: E402
from taskmodel import Field, Task  # noqa: E402
from topics import registry  # noqa: E402
from topics.ipv6 import (  # noqa: E402
    PRAEFIX_PREFIXES,
    SUBNETZ_SHAPES,
    TYPES,
    address_type,
    compress,
    groups_to_int,
    int_to_groups,
    kuerzen_variant,
    normalize_mac,
    praefix_variant,
)

DIFFS = ("leicht", "mittel", "schwer")
PER_COMBINATION = 20


def combinations():
    for topic in registry.all():
        for kind, variants in topic.variants.items():
            for variant in variants:
                for diff in DIFFS:
                    yield topic, kind, variant, diff


def check_variant_property(topic_key: str, kind: str, variant: str, task: Task) -> None:
    """Prüft, ob die Aufgabe hält, was die Unterkategorie verspricht."""
    if topic_key == "subnetting" and kind in generator.OCTET_KINDS:
        assert task.prefix in generator.OCTET_PREFIXES[variant], (kind, variant, task.prefix)
        assert generator.octet_variant(task.prefix) == variant
    elif topic_key == "subnetting" and kind == "subnetting":
        assert (task.hosts_needed is not None) == (variant == "hosts"), (variant, task.hosts_needed)
        if variant == "hosts":
            assert task.hosts_needed >= 3 and [f.key for f in task.fields] == ["cidr", "anzahl", "netz", "broadcast"]
    elif kind == "kuerzen":
        assert kuerzen_variant(int_to_groups(task.ip)) == variant
        assert ("::" in task.fields[0].expected) == (variant != "einzeln"), (variant, task.fields[0].expected)
    elif kind == "praefix":
        assert task.prefix in PRAEFIX_PREFIXES[variant] and praefix_variant(task.prefix) == variant
    elif kind == "subnetz":
        assert (task.prefix, task.subnet_count) == SUBNETZ_SHAPES[variant], (variant, task.prefix, task.subnet_count)
    elif kind == "eui64":
        key = {"iid": "iid", "linklocal": "adresse", "slaac": "adresse", "mac": "mac"}[variant]
        assert [f.key for f in task.fields] == [key]
        if variant == "linklocal":
            assert task.fields[0].expected.startswith("fe80::")
        if variant == "slaac":
            assert task.ip2 is not None and task.fields[0].expected.startswith(compress(int_to_groups(task.ip2)[:4] + [1, 1, 1, 1])[:9])
    elif kind == "typ":
        assert task.fields[0].expected in TYPES


def test_every_kind_variant_and_difficulty():
    registry.rng = random.Random(2026)
    seen = 0
    for topic, kind, variant, diff in combinations():
        title = topic.variant_title(kind, variant)
        for _ in range(PER_COMBINATION):
            task = registry.generate(topic.key, diff, [kind], {kind: [variant]})
            where = f"{topic.key}/{kind}/{variant}/{diff}: {task.display}"
            assert task.kind == kind and task.variant == variant and task.variant_label == title, where
            assert topic.verify(task), where
            solution = topic.solve(task)
            assert len(solution.steps) == 5, where
            assert solution.answers == {f.key: f.expected for f in task.fields}, (where, solution.answers)
            for fld in task.fields:
                assert check_field(fld, fld.expected), (where, fld.key, fld.expected)
                if fld.placeholder:
                    assert fld.placeholder.replace("z. B. ", "") != fld.expected, (where, fld.placeholder)
            assert bridge.task_from_dict(json.loads(bridge.to_json(task))) == task, where
            check_variant_property(topic.key, kind, variant, task)
            seen += 1
    assert seen == PER_COMBINATION * 3 * sum(len(v) for t in registry.all() for v in t.variants.values())


def test_unrequested_tasks_are_classified():
    """Ohne gewählte Unterkategorie ordnet das Thema die Aufgabe trotzdem ein (Statistik, „Nur diesen Typ“)."""
    registry.rng = random.Random(7)
    for topic in registry.all():
        for kind, variants in topic.variants.items():
            for diff in DIFFS:
                for _ in range(30):
                    task = registry.generate(topic.key, diff, [kind])
                    if kind == "typ" and task.fields[0].expected == "sitelocal":
                        assert task.variant == ""  # Site-Local ist Antwort, aber kein eigener Schwerpunkt
                        continue
                    assert task.variant in variants, (topic.key, kind, diff, task.variant)
                    assert task.variant_label == "", "ungewählte Unterkategorie darf nicht ins Badge"


def test_difficulty_ranges_stay_without_choice():
    rng = random.Random(5)
    for _ in range(300):
        assert generator.make_task("netz", "leicht", rng).prefix in (8, 16, 24, 25, 26, 27, 28, 29, 30)
        assert generator.make_task("netz", "mittel", rng).prefix >= 16
        assert generator.make_task("subnetting", "mittel", rng).variant == "anzahl"
    # Unterkategorie hat Vorrang: „3. Oktett“ auch bei „Leicht“
    assert {generator.make_task("netz", "leicht", rng, "okt3").prefix for _ in range(200)} == set(range(17, 24))


def test_typ_focus_mixes_target_and_confusers():
    topic = registry.get("ipv6")
    rng = random.Random(9)
    for focus in ("gua", "linklocal", "ula", "multicast", "loopback"):
        tasks = [topic.make("typ", "mittel", rng, focus) for _ in range(400)]
        hits = [t for t in tasks if t.fields[0].expected == focus]
        assert 0.35 <= len(hits) / len(tasks) <= 0.65, (focus, len(hits))
        others = {t.fields[0].expected for t in tasks} - {focus}
        assert len(others) >= 2, (focus, others)  # Verwechslungskandidaten verschiedener Typen
        for t in tasks:
            assert address_type(int_to_groups(t.ip)) == t.fields[0].expected and topic.verify(t)
        if focus != "loopback":
            firsts = {int_to_groups(t.ip)[0] for t in hits}
            assert len(firsts) >= 10, (focus, sorted(firsts))  # über den ganzen Bereich gestreut
    # Link-Local: fe80 bis febf, daneben ff02 (Multicast, Link-Scope), fc/fd und fec0
    tasks = [topic.make("typ", "schwer", rng, "linklocal") for _ in range(600)]
    firsts = {int_to_groups(t.ip)[0] for t in tasks}
    assert any(0xFE80 <= f <= 0xFEBF and f not in (0xFE80,) for f in firsts)
    assert 0xFF02 in firsts and any(0xFC00 <= f <= 0xFDFF for f in firsts) and any(0xFEC0 <= f <= 0xFEFF for f in firsts)
    # Loopback: verschiedene Schreibweisen
    displays = {t.display for t in (topic.make("typ", "mittel", rng, "loopback") for _ in range(300))
                if t.fields[0].expected == "loopback"}
    assert {"::1", "0:0:0:0:0:0:0:1"} <= displays and len(displays) >= 4, displays


def test_sitelocal_has_own_answer():
    topic = registry.get("ipv6")
    assert address_type([0xFEC0] + [0] * 7) == "sitelocal" and address_type([0xFEFF, 1] + [0] * 6) == "sitelocal"
    task = registry.generate("ipv6", "schwer", ["typ"])
    choices = dict(task.fields[0].choices)
    assert choices["sitelocal"] == "Site-Local (veraltet)" and list(choices)[0] == "gua"
    rng = random.Random(3)
    seen = False
    for _ in range(400):
        t = topic.make("typ", "schwer", rng)
        if t.fields[0].expected == "sitelocal":
            seen = True
            assert topic.verify(t) and "veraltet" in topic.solve(t).summary
    assert seen, "Site-Local kommt bei „Schwer“ nie vor"


def test_mac_field_kind():
    for text in ("00:1A:2B:3C:4D:5E", "00-1a-2b-3c-4d-5e", "001a.2b3c.4d5e", "001A2B3C4D5E", " 00:1a:2b:3c:4d:5e "):
        assert normalize_mac(text) == "00:1a:2b:3c:4d:5e", text
    for bad in ("00:1a:2b:3c:4d", "00:1a-2b:3c:4d:5e", "001a.2b3c4d5e", "00:1a:2b:3c:4d:5g", "0:1a:2b:3c:4d:5e:"):
        assert normalize_mac(bad) is None, bad


# ----------------------------------------------------------------------------- Beispiele der Aufgabenstellung
def test_example_subnetting_by_hosts():
    """172.16.0.0/16, mindestens 500 Hosts je Subnetz → /23, 128 Subnetze, Nr. 3 = 172.16.4.0/23, Broadcast 172.16.5.255."""
    task = Task(kind="subnetting", variant="hosts", difficulty="mittel", title="", question="", display="", hint="",
                ip=ip_to_int("172.16.0.0"), prefix=16, hosts_needed=500, subnet_count=128, subnet_index=3,
                fields=[Field("cidr", "", "", "cidr", "23"), Field("anzahl", "", "", "int", "128"),
                        Field("netz", "", "", "ip", "172.16.4.0"), Field("broadcast", "", "", "ip", "172.16.5.255")])
    assert solver.verify_with_ipaddress(task)
    assert solver.solve(task).summary == "/23, 128 Subnetze · Subnetz 3: 172.16.4.0/23"
    task.fields[0] = Field("cidr", "", "", "cidr", "22")  # falscher Präfix muss auffallen
    assert not solver.verify_with_ipaddress(task)


def test_example_eui64():
    """MAC 00:1A:2B:3C:4D:5E → 21a:2bff:fe3c:4d5e → fe80::21a:2bff:fe3c:4d5e bzw. 2001:db8:acad:1:21a:2bff:fe3c:4d5e."""
    topic = registry.get("ipv6")
    mac = 0x001A2B3C4D5E

    def task(variant: str, key: str, expected: str, **extra) -> Task:
        return Task(kind="eui64", variant=variant, difficulty="mittel", title="", question="", hint="", topic="ipv6",
                    display=extra.pop("display", "00:1A:2B:3C:4D:5E"), ip=mac, prefix=64,
                    fields=[Field(key, "", "", {"iid": "ipv6_iid", "mac": "mac"}.get(key, "ipv6"), expected)], **extra)

    cases = [
        task("iid", "iid", "21a:2bff:fe3c:4d5e"),
        task("linklocal", "adresse", "fe80::21a:2bff:fe3c:4d5e"),
        task("slaac", "adresse", "2001:db8:acad:1:21a:2bff:fe3c:4d5e",
             ip2=groups_to_int([0x2001, 0xDB8, 0xACAD, 1, 0, 0, 0, 0])),
        task("mac", "mac", "00:1a:2b:3c:4d:5e", display="21a:2bff:fe3c:4d5e"),
    ]
    for t in cases:
        assert topic.verify(t), t.variant
        assert topic.solve(t).answers == {t.fields[0].key: t.fields[0].expected}, (t.variant, topic.solve(t).answers)


def test_example_ipv6_subnet_52():
    """2001:db8:abcd::/48 in /52 teilen, Subnetz Nr. 3 (Nr. 0 ist das erste) = 2001:db8:abcd:3000::/52."""
    topic = registry.get("ipv6")
    t = Task(kind="subnetz", variant="48_52", difficulty="mittel", title="", question="", hint="", topic="ipv6",
             display="2001:db8:abcd::/48", ip=groups_to_int([0x2001, 0xDB8, 0xABCD, 0, 0, 0, 0, 0]), prefix=48,
             subnet_index=3, subnet_count=52, fields=[Field("praefix", "", "", "ipv6_prefix", "2001:db8:abcd:3000::/52", strict=True)])
    assert topic.verify(t) and topic.solve(t).answers == {"praefix": "2001:db8:abcd:3000::/52"}


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Unterkategorie-Inhaltstests bestanden.")
