"""Neue, schwierigere Aufgabentypen: VLSM, Sammelroute, Adressart, Solicited-Node, Multicast-Scope,
erste/letzte Adresse, „Liegt im Präfix?“.

Ausführen mit:  python tests/test_neue_typen.py
Je Typ × Schwierigkeit 20 Aufgaben (verify, 5 Schritte, Antworten, Brücken-Roundtrip, Hinweis ohne Lösung)
und die Beispiele aus der Aufgabenstellung.
"""
from __future__ import annotations

import html
import json
import os
import random
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.append(os.path.join(ROOT, "web", "py"))

import bridge  # noqa: E402
import solver  # noqa: E402
from solver import check_field, int_to_ip, ip_to_int, vlsm_plan  # noqa: E402
from taskmodel import Field, Task  # noqa: E402
from topics import registry  # noqa: E402
from topics.ipv6 import groups_to_int, parse_groups  # noqa: E402

NEW_KINDS = {
    "subnetting": ["vlsm", "zusammenfassen", "adressart"],
    "ipv6": ["solicited_node", "mc_scope", "bereich6", "im_praefix"],
}


def plain(text: str) -> str:
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<sup>(.*?)</sup>", r"^\1", text)
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def test_generated_tasks():
    registry.rng = random.Random(404)
    for topic_key, kinds in NEW_KINDS.items():
        topic = registry.get(topic_key)
        for kind in kinds:
            for diff in ("leicht", "mittel", "schwer"):
                for _ in range(20):
                    task = registry.generate_kind(topic_key, kind, diff)
                    where = f"{kind}/{diff}: {task.display}"
                    assert topic.verify(task), where
                    solution = topic.solve(task)
                    assert len(solution.steps) == 5, where
                    assert solution.answers == {f.key: f.expected for f in task.fields}, (where, solution.answers)
                    texts = "\n".join(plain(s.text) for s in solution.steps)
                    assert "None" not in texts and "[]" not in texts, where
                    for fld in task.fields:
                        assert check_field(fld, fld.expected), (where, fld.key)
                        if fld.kind not in ("bool", "choice"):
                            assert fld.expected not in task.hint, (where, "Hinweis verrät", fld.expected)
                            assert fld.placeholder.replace("z. B. ", "") != fld.expected, where
                    assert bridge.task_from_dict(json.loads(bridge.to_json(task))) == task, where


def test_new_kinds_only_by_default_from_hard():
    for topic_key, kinds in NEW_KINDS.items():
        topic = registry.get(topic_key)
        for kind in kinds:
            assert kind in topic.default_kinds("schwer"), kind
            assert kind not in topic.default_kinds("leicht") and kind not in topic.default_kinds("mittel"), kind


# ----------------------------------------------------------------------------- IPv4
def test_vlsm_example_and_rules():
    """192.168.10.0/24, A = 100, B = 50, C = 20, D = 10 → A /25, B .128/26, C .192/27 (Broadcast .223), D .224/28."""
    demands = [["A", 100], ["B", 50], ["C", 20], ["D", 10]]
    plan = vlsm_plan(ip_to_int("192.168.10.0"), 24, demands)
    assert [(n, p, int_to_ip(net)) for n, _, p, net in plan] == [
        ("A", 25, "192.168.10.0"), ("B", 26, "192.168.10.128"), ("C", 27, "192.168.10.192"), ("D", 28, "192.168.10.224")]
    task = Task(kind="vlsm", difficulty="mittel", title="", question="", display="", hint="",
                ip=ip_to_int("192.168.10.0"), prefix=24, data={"demands": demands, "target": "C"},
                fields=[Field("netz", "", "", "ip", "192.168.10.192"), Field("cidr", "", "", "cidr", "27"),
                        Field("broadcast", "", "", "ip", "192.168.10.223")])
    assert solver.verify_with_ipaddress(task)
    assert solver.solve(task).summary == "C: 192.168.10.192/27, Broadcast 192.168.10.223"
    task.fields[2] = Field("broadcast", "", "", "ip", "192.168.10.255")
    assert not solver.verify_with_ipaddress(task)
    # gleicher Bedarf: alphabetisch
    plan = vlsm_plan(ip_to_int("10.0.0.0"), 24, [["D", 50], ["B", 50], ["A", 10]])
    assert [n for n, *_ in plan] == ["B", "D", "A"]
    # erzeugte Aufgaben: Bedarf ≥ 3, kurze Angaben (iPhone), Buchstaben nicht immer der Größe nach
    rng = random.Random(1)
    unsorted = ties = 0
    for _ in range(300):
        t = registry.get("subnetting").make("vlsm", rng.choice(["leicht", "mittel", "schwer"]), rng)
        hosts = [h for _, h in t.data["demands"]]
        assert min(hosts) >= 3 and 3 <= len(hosts) <= 4 and all(len(v) <= 10 for _, v in t.given)
        unsorted += hosts != sorted(hosts, reverse=True)
        ties += len(set(hosts)) < len(hosts)
        assert solver.verify_with_ipaddress(t)
    assert unsorted > 100 and ties > 0, (unsorted, ties)


def test_summary_route_example_and_extra_networks():
    """192.168.4.0/24 bis 192.168.7.0/24 → 192.168.4.0/22; nicht ausgerichtete Netze → Zusatznetze im Lösungsweg."""
    task = Task(kind="zusammenfassen", difficulty="mittel", title="", question="", display="", hint="",
                ip=ip_to_int("192.168.4.0"), ip2=ip_to_int("192.168.7.0"), prefix=24, subnet_count=4,
                fields=[Field("netz", "", "", "ip", "192.168.4.0"), Field("cidr", "", "", "cidr", "22")])
    assert solver.verify_with_ipaddress(task)
    assert "genau die gegebenen Netze" in plain(solver.solve(task).steps[3].text)
    task = Task(kind="zusammenfassen", difficulty="mittel", title="", question="", display="", hint="",
                ip=ip_to_int("192.168.3.0"), ip2=ip_to_int("192.168.4.0"), prefix=24, subnet_count=2,
                fields=[Field("netz", "", "", "ip", "192.168.0.0"), Field("cidr", "", "", "cidr", "21")])
    assert solver.verify_with_ipaddress(task)
    text = plain(solver.solve(task).steps[3].text)
    assert "6 Netze mehr als gegeben" in text and "3 davor" in text, text
    rng = random.Random(2)
    kinds = set()
    for _ in range(200):
        t = registry.get("subnetting").make("zusammenfassen", "schwer", rng)
        assert 2 <= t.subnet_count <= 8
        kinds.add("mehr als gegeben" in plain(solver.solve(t).steps[3].text))
    assert kinds == {True, False}, "es gibt nur ausgerichtete oder nur schiefe Aufgaben"


def test_address_kind_example():
    """10.1.2.63/26 → Broadcast; die Bit-Anzeige bleibt aus (sie würde die Lösung zeigen)."""
    task = Task(kind="adressart", difficulty="mittel", title="", question="", display="", hint="",
                ip=ip_to_int("10.1.2.63"), prefix=26,
                fields=[Field("art", "", "", "choice", "broadcast", choices=[("netz", ""), ("broadcast", ""), ("host", "")])])
    assert solver.verify_with_ipaddress(task) and solver.solve(task).summary == "Broadcast-Adresse"
    rng = random.Random(3)
    seen = set()
    for _ in range(150):
        t = registry.get("subnetting").make("adressart", "schwer", rng)
        assert not t.show_bits and t.fields[0].kind == "choice" and len(t.fields) == 1
        seen.add(t.fields[0].expected)
    assert seen == {"netz", "broadcast", "host"}


# ----------------------------------------------------------------------------- IPv6
def _v6(kind: str, display: str, fields: list[Field], **kw) -> Task:
    return Task(kind=kind, difficulty="mittel", title="", question="", hint="", topic="ipv6", display=display,
                fields=fields, **kw)


def test_ipv6_examples():
    topic = registry.get("ipv6")
    addr = groups_to_int(parse_groups("2001:db8:acad:1:21a:2bff:fe3c:4d5e"))
    t = _v6("solicited_node", "2001:db8:acad:1:21a:2bff:fe3c:4d5e",
            [Field("adresse", "", "", "ipv6", "ff02::1:ff3c:4d5e")], ip=addr)
    assert topic.verify(t) and topic.solve(t).answers == {"adresse": "ff02::1:ff3c:4d5e"}
    for text, scope in (("ff02::1", "link_local"), ("ff05::1:3", "site_local"), ("ff0e::101", "global"), ("ff18::1", "org_local")):
        t = _v6("mc_scope", text, [Field("scope", "", "", "choice", scope)], ip=groups_to_int(parse_groups(text)))
        assert topic.verify(t) and topic.solve(t).answers == {"scope": scope}, text
    net = groups_to_int(parse_groups("2001:db8:a:40::"))
    t = _v6("bereich6", "2001:db8:a:40::/58",
            [Field("erste", "", "", "ipv6", "2001:db8:a:40::"), Field("letzte", "", "", "ipv6", "2001:db8:a:7f:ffff:ffff:ffff:ffff")],
            ip=net, prefix=58)
    assert topic.verify(t)
    assert topic.solve(t).answers == {"erste": "2001:db8:a:40::", "letzte": "2001:db8:a:7f:ffff:ffff:ffff:ffff"}
    for text, inside in (("2001:db8:a:7f::1", "ja"), ("2001:db8:a:40::", "ja"), ("2001:db8:a:80::1", "nein"),
                         ("2001:db8:a:3f:ffff::", "nein")):
        t = _v6("im_praefix", text, [Field("drin", "", "", "bool", inside)],
                ip=groups_to_int(parse_groups(text)), ip2=net, prefix=58)
        assert topic.verify(t) and topic.solve(t).answers == {"drin": inside}, text


def test_ipv6_new_kinds_cover_their_cases():
    topic = registry.get("ipv6")
    rng = random.Random(6)
    scopes, flags, inside, short_tail = set(), set(), set(), False
    for _ in range(300):
        t = topic.make("mc_scope", "schwer", rng)
        scopes.add(t.fields[0].expected)
        flags.add((t.ip >> 116) & 0xF)
        t = topic.make("im_praefix", "schwer", rng)
        inside.add(t.fields[0].expected)
        t = topic.make("solicited_node", "schwer", rng)
        short_tail |= t.fields[0].expected.startswith("ff02::1:ff0")
    assert scopes == {"interface_local", "link_local", "site_local", "org_local", "global"}, scopes
    assert flags == {0, 1, 3}, flags  # bei „Schwer“ auch Flags ≠ 0: der Scope ist die VIERTE Ziffer
    assert inside == {"ja", "nein"} and short_tail
    # „mitten im Nibble“ kommt bei erster/letzter Adresse ab „Schwer“ vor
    assert any(topic.make("bereich6", "schwer", rng).prefix % 4 for _ in range(100))


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"OK  {name}")
    print("Alle Tests der neuen Aufgabentypen bestanden.")
