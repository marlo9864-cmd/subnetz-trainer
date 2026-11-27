"""Gibt erzeugte Aufgaben samt Lösungsweg als Klartext aus – zum inhaltlichen Gegenlesen.

Beispiele:
  python tools/dump_tasks.py --topic subnetting --kind netz --difficulty mittel --count 10 --seed 1
  python tools/dump_tasks.py --topic zahlensysteme --all --count 2
  python tools/dump_tasks.py --all            (alle Themen, alle Typen)
  python tools/dump_tasks.py --topic ipv6 --all --count 2 --variant alle   (jede Unterkategorie einzeln)
  python tools/dump_tasks.py --kind netz --variant okt3 --difficulty leicht
"""
from __future__ import annotations

import argparse
import html
import os
import random
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from solver import to_binary  # noqa: E402
from topics import registry  # noqa: E402

DIFFICULTIES = ("leicht", "mittel", "schwer")


def plain(text: str) -> str:
    """HTML-Teilmenge des Lösungswegs in lesbaren Klartext wandeln."""
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<sup>(.*?)</sup>", r"^\1", text)
    text = re.sub(r"<sub>(.*?)</sub>", r"_\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    return html.unescape(text)


def dump(topic_key: str, kind: str, difficulty: str, count: int, seed: int, variant: str = "") -> None:
    topic = registry.get(topic_key)
    rng = random.Random(seed)
    for n in range(1, count + 1):
        # wie registry.generate: Unterkategorie nur an Typen übergeben, die welche haben
        task = topic.make(kind, difficulty, rng, variant) if variant else topic.make(kind, difficulty, rng)
        sol = topic.solve(task)
        print("=" * 78)
        where = f"{topic.key} / {kind}" + (f" · {variant}" if variant else "") + f" / {difficulty} / Nr. {n}"
        print(f"[{where}]  {task.title}")
        if task.variant:
            gewaehlt = "gewählt" if variant else "eingeordnet"
            print(f"Unterkat.: {topic.variant_title(kind, task.variant) or task.variant} ({gewaehlt})")
        print(f"Frage:    {task.question}")
        print(f"Anzeige:  {task.display}")
        for key, value in task.given:
            print(f"Angabe:   {key}: {value}")
        if task.show_bits:
            print(f"Bits:     {to_binary(task.ip)}  (Präfix {task.prefix})")
            if task.ip2 is not None:
                print(f"Bits 2:   {to_binary(task.ip2)}")
        print(f"Hinweis:  {task.hint}")
        for fld in task.fields:
            print(f"Feld:     {fld.label} [{fld.kind}] -> erwartet {fld.expected}   (Platzhalter: {fld.placeholder!r})")
        print(f"Kurz:     {sol.summary}")
        for i, step in enumerate(sol.steps, start=1):
            print(f"  Schritt {i}: {step.title}")
            for line in plain(step.text).splitlines():
                print(f"      {line}")
            for row in step.bits:
                print(f"      [Bits] {row.label}: {to_binary(row.value)} /{row.prefix}  {row.caption}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--topic", choices=registry.keys(), help="Thema (Standard: alle bzw. das des Typs)")
    ap.add_argument("--kind", help="Aufgabentyp")
    ap.add_argument("--difficulty", choices=DIFFICULTIES, help="Schwierigkeit (Standard: alle)")
    ap.add_argument("--count", type=int, default=5, help="Aufgaben pro Kombination")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--all", action="store_true", help="alle Typen")
    ap.add_argument("--variant", help='Unterkategorie (Schlüssel, z. B. okt3) oder "alle" für jede Unterkategorie einzeln')
    args = ap.parse_args()

    if args.kind:
        topic = registry.topic_of_kind(args.kind)
        if topic is None:
            ap.error(f"Unbekannter Aufgabentyp: {args.kind}. Bekannt: {', '.join(registry.all_kinds())}")
        pairs = [(topic.key, args.kind)]
    else:
        topics = [registry.get(args.topic)] if args.topic else registry.all()
        pairs = [(t.key, k) for t in topics for k in t.kinds]
    diffs = [args.difficulty] if args.difficulty else list(DIFFICULTIES)
    for topic_key, kind in pairs:
        known = list(registry.get(topic_key).kind_variants(kind))
        variants = [""]
        if args.variant:
            if args.variant.lower() in ("all", "alle"):
                variants = known or [""]
            elif args.variant in known:
                variants = [args.variant]
            elif args.kind:
                ap.error(f"Unbekannte Unterkategorie {args.variant!r} für {kind}. Bekannt: {', '.join(known) or 'keine'}")
            else:
                continue  # dieser Typ hat die Unterkategorie nicht
        for variant in variants:
            for diff in diffs:
                dump(topic_key, kind, diff, args.count, args.seed, variant)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    main()
