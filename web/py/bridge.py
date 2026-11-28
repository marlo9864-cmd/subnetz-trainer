"""Brücke zwischen der Python-Fachlogik und der Web-Oberfläche (läuft in Pyodide im Browser).

Die Oberfläche (JavaScript) spricht ausschließlich über diese Funktionen mit der Logik.
Alle Ein- und Ausgaben sind JSON-Text, damit nichts an Qt oder Python-Objekten hängt:

    topics_json()                         Themen mit Aufgabentypen (samt Unterkategorien), Standardauswahl, Hilfetexten
    difficulties_json()                   Schwierigkeitsgrade (Schlüssel -> Anzeigename)
    field_kinds_json()                    Feldtypen: Eingabe-Regex und Platzhalter
    generate_json(topic, diff, kinds, variants)
                                          neue Aufgabe (kinds = JSON-Liste oder "", variants = JSON-Objekt
                                          {typ: [unterkategorie, …]} oder "" – fehlt ein Typ: alle)
    generate_kind_json(topic, kind, diff, variant)  Aufgabe eines bestimmten Typs (variant optional)
    generate_item_json(topic, kind, item, diff)     dieselbe Art Aufgabe zu einem Lernstand-Eintrag
                                          (Wiederholung falscher Einträge) oder null
    check_json(task, answers)             Antworten prüfen -> {"ok": bool, "fields": {key: bool}}
    solve_json(task)                      Lösung + fünf Schritte (mit Bit-Zeilen)
    verify_json(task)                     unabhängige Kontrolle der Aufgabe (Standardbibliothek)
    cheatsheet_prefix_json(task)          Präfix, den der Subnetting-Spickzettel hervorhebt (-1 = keiner)
    cheatsheet_json()                     Zahlen für die Spickzettel (CIDR-Tabelle, Hex-Tabelle, Oktett-Werte,
                                          Port-Tabelle)
    kind_title_json(kind) / kind_short_json(kind)

Aufgaben werden mit ``dataclasses.asdict`` serialisiert und mit :func:`task_from_dict` wieder zu
einem :class:`taskmodel.Task`. Ganzzahlen jenseits von 2^53 (IPv6-Adressen) reisen als Text, weil
JavaScript größere Zahlen nicht exakt darstellen kann; beim Zurückwandeln werden sie wieder ``int``.

Dieses Modul benutzt kein Qt und keine Browser-API – es lässt sich auch mit CPython testen
(tests/test_bridge.py).
"""
from __future__ import annotations

import dataclasses
import json
import random
from typing import Any

import solver
from generator import DIFFICULTIES
from taskmodel import FIELD_KINDS, BitRow, Field, Solution, Step, Task
from topics import DEFAULT_TOPIC, registry

BIG = 1 << 53  # ab hier verliert JavaScript (double) Genauigkeit

_TASK_FIELDS = {f.name: f for f in dataclasses.fields(Task)}
_INT_FIELDS = {name for name, f in _TASK_FIELDS.items() if f.type in ("int", "int | None")}


# ----------------------------------------------------------------------------
# JSON-Hilfen
# ----------------------------------------------------------------------------

def _jsonable(obj: Any) -> Any:
    """Macht ein Objekt JSON-tauglich: Datenklassen -> dict, große ints -> str, Tupel -> Listen."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return {f.name: _jsonable(getattr(obj, f.name)) for f in dataclasses.fields(obj)}
    if isinstance(obj, bool) or obj is None or isinstance(obj, (str, float)):
        return obj
    if isinstance(obj, int):
        return str(obj) if abs(obj) >= BIG else obj
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple, set)):
        return [_jsonable(v) for v in obj]
    return str(obj)


def to_json(obj: Any) -> str:
    return json.dumps(_jsonable(obj), ensure_ascii=False)


def _int_or_none(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


# ----------------------------------------------------------------------------
# Aufgaben hin und zurück
# ----------------------------------------------------------------------------

def task_to_dict(task: Task) -> dict:
    return _jsonable(task)


def task_from_dict(data: dict) -> Task:
    """Baut aus dem JSON-Abbild wieder ein Task-Objekt (gleich dem Original)."""
    kwargs: dict[str, Any] = {}
    for name, f in _TASK_FIELDS.items():
        if name not in data:
            continue
        value = data[name]
        if name == "fields":
            value = [_field_from_dict(v) for v in value]
        elif name == "given":
            value = [tuple(pair) for pair in value]
        elif name in _INT_FIELDS:
            value = _int_or_none(value)
            if value is None and f.type == "int":
                value = 0
        kwargs[name] = value
    return Task(**kwargs)


def _field_from_dict(data: dict) -> Field:
    kwargs = dict(data)
    if "choices" in kwargs:
        kwargs["choices"] = [tuple(pair) for pair in kwargs["choices"]]
    return Field(**kwargs)


def task_from_json(text: str) -> Task:
    return task_from_dict(json.loads(text))


def solution_to_dict(solution: Solution) -> dict:
    return _jsonable(solution)


def solution_from_dict(data: dict) -> Solution:
    steps = [Step(s["title"], s["text"], [BitRow(**{**b, "value": int(b["value"])}) for b in s.get("bits", [])])
             for s in data["steps"]]
    return Solution(dict(data["answers"]), data["summary"], steps)


# ----------------------------------------------------------------------------
# Für die Oberfläche
# ----------------------------------------------------------------------------

def topics_json() -> str:
    result = []
    for t in registry.all():
        result.append({
            "key": t.key,
            "title": t.title,
            "short": t.short,
            "subtitle": t.subtitle,
            "icon": t.icon,
            "kinds": [{"key": k, "title": title, "desc": desc, "short": t.kind_short(k),
                       "variants": [{"key": v, "title": vt, "desc": vd} for v, (vt, vd) in t.kind_variants(k).items()]}
                      for k, (title, desc) in t.kinds.items()],
            "default_kinds": {d: t.default_kinds(d) for d in DIFFICULTIES},
            "difficulty_help": t.difficulty_help,
            "prefix_answer_kinds": sorted(t.prefix_answer_kinds),
            # Lernstand (optional): Gruppen mit ihren Einträgen in Lernreihenfolge
            "item_groups": [{"key": g, "title": t.item_group_titles.get(g, g), "items": list(items)}
                            for g, items in t.item_groups.items()],
        })
    return to_json({"default_topic": DEFAULT_TOPIC, "topics": result})


def difficulties_json() -> str:
    return to_json(DIFFICULTIES)


def field_kinds_json() -> str:
    return to_json({k: {"pattern": fk.pattern, "placeholders": fk.placeholders} for k, fk in FIELD_KINDS.items()})


def _kinds_arg(kinds_json: str | None) -> list[str] | None:
    if not kinds_json:
        return None
    value = json.loads(kinds_json)
    return [str(k) for k in value] if isinstance(value, list) and value else None


def _variants_arg(variants_json: str | None) -> dict[str, list[str]] | None:
    if not variants_json:
        return None
    value = json.loads(variants_json)
    if not isinstance(value, dict):
        return None
    return {str(k): [str(v) for v in vs] for k, vs in value.items() if isinstance(vs, list)}


def generate_json(topic: str, difficulty: str, kinds_json: str = "", variants_json: str = "") -> str:
    return to_json(registry.generate(topic, difficulty, _kinds_arg(kinds_json), _variants_arg(variants_json)))


def generate_kind_json(topic: str, kind: str, difficulty: str, variant: str = "") -> str:
    return to_json(registry.generate_kind(topic, kind, difficulty, variant))


def generate_item_json(topic: str, kind: str, item: str, difficulty: str) -> str:
    return to_json(registry.generate_item(topic, kind, item, difficulty))


def check_json(task_json: str, answers_json: str) -> str:
    task = task_from_json(task_json)
    answers = json.loads(answers_json or "{}")
    fields = {f.key: solver.check_field(f, str(answers.get(f.key, "") or "")) for f in task.fields}
    return to_json({"ok": all(fields.values()), "fields": fields})


def solve_json(task_json: str) -> str:
    return to_json(registry.solve(task_from_json(task_json)))


def verify_json(task_json: str) -> str:
    return to_json(bool(registry.verify(task_from_json(task_json))))


def cheatsheet_prefix_json(task_json: str) -> str:
    return to_json(task_from_json(task_json).cheatsheet_prefix)


def kind_title_json(kind: str) -> str:
    return to_json(registry.kind_title(kind))


def kind_short_json(kind: str) -> str:
    return to_json(registry.kind_short(kind))


def cheatsheet_json() -> str:
    """Zahlenmaterial der Spickzettel – aus denselben Funktionen wie die Lösungswege."""
    from topics.ports import cheatsheet_data as ports_cheatsheet
    from topics.zahlensysteme import HEX_DIGITS, to_bin

    subnet_rows = []
    for prefix in range(33):
        subnet_rows.append({
            "prefix": prefix,
            "mask": solver.int_to_ip(solver.mask_from_prefix(prefix)),
            "wildcard": solver.int_to_ip(solver.wildcard(prefix)),
            "addresses": solver.block_size(prefix),
            "hosts": solver.usable_hosts(prefix),
            "subnets_in_24": (2 ** (prefix - 24)) if prefix >= 24 else None,
            "hostbits": 32 - prefix,
        })
    hex_rows = [{"dec": n, "bin": to_bin(n).zfill(4), "hex": HEX_DIGITS[n]} for n in range(16)]
    octet_rows = []
    for ones in range(1, 9):
        mask_val = (0xFF << (8 - ones)) & 0xFF
        octet_rows.append({"ones": ones, "mask": mask_val, "block": 256 - mask_val})
    return to_json({
        "subnet_rows": subnet_rows,
        "hex_rows": hex_rows,
        "octet_rows": octet_rows,
        "powers_of_two": [2 ** i for i in range(17)],
        "powers_of_sixteen": [16 ** i for i in range(5)],
        "ports": ports_cheatsheet(),
    })


def seed(value: int) -> None:
    """Zufall festlegen (nur für Tests)."""
    registry.rng = random.Random(int(value))
