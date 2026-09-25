"""Themen-Schnittstelle. Die Datenklassen (Task, Field, Step …) liegen in taskmodel.py.

Ein neues Thema anlegen:
1. Datei ``topics/<name>.py`` mit einer Klasse, die von :class:`Topic` erbt.
2. ``kinds`` (Aufgabentypen), ``make()`` (Aufgabe erzeugen), ``solve()`` (Lösung + 5 Schritte)
   und ``verify()`` (unabhängige Kontrolle, z. B. mit der Standardbibliothek) ausfüllen.
3. Die Klasse in ``topics/__init__.py`` in ``TOPICS`` eintragen – fertig.
   Üben, Prüfung, Spickzettel, Statistik und Einstellungen greifen nur über die Registry auf Themen zu.
   (Ein eigenes Spickzettel-Blatt bekommt das Thema in ui/pages/cheatsheet.py.)
"""
from __future__ import annotations

import random

from taskmodel import (  # noqa: F401  (Re-Export, damit Themen nur topics.base importieren müssen)
    FIELD_KINDS,
    BitRow,
    Field,
    Solution,
    Step,
    Task,
    field_kind,
    mono,
    placeholder_for,
    register_field_kind,
)


class Topic:
    """Schnittstelle eines Themas. Unterklassen füllen die Klassenattribute und drei Methoden."""

    key: str = ""
    title: str = ""            # z. B. "IPv4-Subnetting"
    short: str = ""            # kurze Bezeichnung für Umschalter, z. B. "Subnetting"
    subtitle: str = ""         # Untertitel auf der Übungsseite
    icon: str = "info"         # Icon-Name aus ui/icons.py
    kinds: dict[str, tuple[str, str]] = {}          # key -> (Titel, Kurzbeschreibung)
    short_names: dict[str, str] = {}                # key -> Kurzname für Diagramme
    default_kinds_by_difficulty: dict[str, list[str]] = {}
    difficulty_help: str = ""  # Erklärung der Schwierigkeitsgrade (Einstellungen)
    prefix_answer_kinds: set[str] = set()           # nur Subnetting: Typen, deren Lösung der Präfix ist

    def make(self, kind: str, difficulty: str, rng: random.Random) -> Task:
        raise NotImplementedError

    def solve(self, task: Task) -> Solution:
        raise NotImplementedError

    def verify(self, task: Task) -> bool:
        """Unabhängige Kontrolle der erwarteten Antworten (Standardbibliothek erlaubt)."""
        raise NotImplementedError

    def default_kinds(self, difficulty: str) -> list[str]:
        return list(self.default_kinds_by_difficulty.get(difficulty) or self.kinds)

    def kind_short(self, kind: str) -> str:
        return self.short_names.get(kind) or self.kinds[kind][0]
