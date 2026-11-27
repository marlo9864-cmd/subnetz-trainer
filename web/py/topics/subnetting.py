"""Thema „IPv4-Subnetting“ – bindet generator.py und solver.py an die Themen-Schnittstelle an."""
from __future__ import annotations

import random

import generator
import solver
from topics.base import Solution, Task, Topic


class SubnettingTopic(Topic):
    key = "subnetting"
    title = "IPv4-Subnetting"
    short = "Subnetting"
    subtitle = "Netzadresse, Broadcast, Hostbereich, Masken und Subnetze."
    icon = "logo"
    kinds = generator.KINDS
    short_names = {
        "netz": "Netzadresse",
        "broadcast": "Broadcast",
        "bereich": "Host-Bereich",
        "hosts": "Anzahl Hosts",
        "maske": "Subnetzmaske",
        "cidr": "Präfixlänge",
        "gleiches_netz": "Gleiches Netz",
        "praefix_hosts": "Präfix f. Hosts",
        "subnetting": "Subnetting",
        "vlsm": "VLSM",
        "zusammenfassen": "Sammelroute",
        "adressart": "Adressart",
    }
    default_kinds_by_difficulty = generator.DEFAULT_KINDS_BY_DIFFICULTY
    difficulty_help = ("Leicht: /8, /16, /24–/30 · Mittel: /16–/30 · Schwer: /8–/30 inkl. Subnetting, VLSM, "
                       "Sammelrouten und Adressart.")
    prefix_answer_kinds = generator.KINDS_WITH_PREFIX_ANSWER
    variants = generator.VARIANTS

    def make(self, kind: str, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        return generator.make_task(kind, difficulty, rng, variant)

    def solve(self, task: Task) -> Solution:
        return solver.solve(task)

    def verify(self, task: Task) -> bool:
        return solver.verify_with_ipaddress(task)
