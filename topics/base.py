"""Themen-Schnittstelle. Die Datenklassen (Task, Field, Step …) liegen in taskmodel.py.

Ein neues Thema anlegen:
1. Datei ``topics/<name>.py`` mit einer Klasse, die von :class:`Topic` erbt.
2. ``kinds`` (Aufgabentypen), ``make()`` (Aufgabe erzeugen), ``solve()`` (Lösung + 5 Schritte)
   und ``verify()`` (unabhängige Kontrolle, z. B. mit der Standardbibliothek) ausfüllen.
3. Die Klasse in ``topics/__init__.py`` in ``TOPICS`` eintragen – fertig.
   Üben, Prüfung, Spickzettel, Statistik und Einstellungen greifen nur über die Registry auf Themen zu.
   (Ein eigenes Spickzettel-Blatt bekommt das Thema in ui/pages/cheatsheet.py.)

Unterkategorien (optional): ``variants = {typ: {schlüssel: (Titel, Kurzbeschreibung)}}``. Für Typen
mit Unterkategorien ruft die Registry ``make(kind, difficulty, rng, variant)`` auf – ``variant`` ist
der gewählte Schlüssel oder ``""`` (keine Vorgabe: Verteilung wie bei der Schwierigkeit). Eine
gewählte Unterkategorie hat Vorrang vor dem Zahlenbereich der Schwierigkeit. ``make`` trägt die
Unterkategorie der erzeugten Aufgabe in ``Task.variant`` ein, auch ohne Vorgabe. Themen ohne
Unterkategorien brauchen nichts davon; ihr ``make`` bekommt weiter genau drei Argumente.

Lernstand (optional): Themen, deren Aufgaben an festen Einträgen hängen (z. B. einzelne Ports),
tragen den Eintrag in ``Task.data["item"]`` ein und beschreiben ihre Gruppen in ``item_groups``
(``{gruppe: [eintrag, …]}``, Reihenfolge = Lernreihenfolge) mit Titeln in ``item_group_titles``.
Ein Gruppenschlüssel, der zugleich Unterkategorie ist, erlaubt den Knopf „weiter mit der nächsten
Gruppe“. ``make_item(kind, item, difficulty, rng)`` erzeugt dieselbe Art Aufgabe noch einmal zu
einem Eintrag (Wiederholung falsch beantworteter Einträge); ``None`` = geht nicht.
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
    variants: dict[str, dict[str, tuple[str, str]]] = {}  # Typ -> {Unterkategorie: (Titel, Kurzbeschreibung)}
    item_groups: dict[str, list[str]] = {}          # Lernstand: Gruppe -> Einträge (leer = kein Lernstand)
    item_group_titles: dict[str, str] = {}          # Gruppe -> Titel

    def make(self, kind: str, difficulty: str, rng: random.Random, variant: str = "") -> Task:
        """Neue Aufgabe. ``variant`` kommt nur bei Typen mit Unterkategorien an (siehe oben)."""
        raise NotImplementedError

    def make_item(self, kind: str, item: str, difficulty: str, rng: random.Random) -> Task | None:
        """Aufgabe dieses Typs zu einem bestimmten Lernstand-Eintrag (optional, siehe oben)."""
        return None

    def solve(self, task: Task) -> Solution:
        raise NotImplementedError

    def verify(self, task: Task) -> bool:
        """Unabhängige Kontrolle der erwarteten Antworten (Standardbibliothek erlaubt)."""
        raise NotImplementedError

    def default_kinds(self, difficulty: str) -> list[str]:
        return list(self.default_kinds_by_difficulty.get(difficulty) or self.kinds)

    def kind_short(self, kind: str) -> str:
        return self.short_names.get(kind) or self.kinds[kind][0]

    def kind_variants(self, kind: str) -> dict[str, tuple[str, str]]:
        """Unterkategorien eines Typs (leer = keine)."""
        return self.variants.get(kind, {})

    def variant_title(self, kind: str, variant: str) -> str:
        entry = self.kind_variants(kind).get(variant)
        return entry[0] if entry else ""
