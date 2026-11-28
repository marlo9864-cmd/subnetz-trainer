"""Themen-Registry: alle verfügbaren Themen und der Zugriff darauf.

Neues Thema: Klasse in ``TOPICS`` eintragen (siehe topics/base.py).
"""
from __future__ import annotations

import random

from topics.base import Field, Solution, Task, Topic  # noqa: F401  (Re-Export)
from topics.subnetting import SubnettingTopic
from topics.zahlensysteme import ZahlensystemeTopic
from topics.ipv6 import IPv6Topic
from topics.ports import PortsTopic

TOPICS: dict[str, Topic] = {t.key: t for t in (SubnettingTopic(), ZahlensystemeTopic(), IPv6Topic(), PortsTopic())}
DEFAULT_TOPIC = "subnetting"
MAX_REPEAT_TRIES = 30  # so oft wird neu erzeugt, damit nicht zweimal dieselbe Aufgabe kommt


def _task_key(task: Task) -> tuple:
    """Was „dieselbe Aufgabe“ ausmacht: Typ, Frage, Anzeige und Zusatzangaben."""
    return task.kind, task.question, task.display, tuple(tuple(g) for g in task.given)


class _Registry:
    """Bequemer Zugriff auf Themen und ihre Aufgabentypen."""

    def __init__(self) -> None:
        self.rng = random.Random()
        self._last_kind: str | None = None
        self._last_key: tuple | None = None

    # ---- Themen
    def all(self) -> list[Topic]:
        return list(TOPICS.values())

    def get(self, key: str) -> Topic:
        return TOPICS.get(key) or TOPICS[DEFAULT_TOPIC]

    def keys(self) -> list[str]:
        return list(TOPICS)

    # ---- Aufgabentypen
    def all_kinds(self) -> list[str]:
        return [k for t in TOPICS.values() for k in t.kinds]

    def topic_of_kind(self, kind: str) -> Topic | None:
        for t in TOPICS.values():
            if kind in t.kinds:
                return t
        return None

    def kind_title(self, kind: str) -> str:
        t = self.topic_of_kind(kind)
        return t.kinds[kind][0] if t else kind

    def kind_short(self, kind: str) -> str:
        t = self.topic_of_kind(kind)
        return t.kind_short(kind) if t else kind

    def entry_title(self, kind: str, variant: str = "", short: bool = False) -> str:
        """„Typ · Unterkategorie“ für Statistik und Fokus (ohne Unterkategorie nur der Typ)."""
        t = self.topic_of_kind(kind)
        if t is None:
            return kind
        name = t.kind_short(kind) if short else t.kinds[kind][0]
        title = t.variant_title(kind, variant)
        return f"{name} · {title}" if title else name

    # ---- Unterkategorien
    @staticmethod
    def clean_variants(topic: Topic, variants: dict | None) -> dict[str, list[str]]:
        """Gültige Auswahl je Typ, in der Reihenfolge des Themas. Fehlt ein Typ oder ist seine
        Liste leer bzw. vollständig, gelten alle Unterkategorien (der Typ taucht dann nicht auf)."""
        result: dict[str, list[str]] = {}
        if not isinstance(variants, dict):
            return result
        for kind, chosen in variants.items():
            valid = topic.kind_variants(kind) if kind in topic.kinds else {}
            if not valid or not isinstance(chosen, (list, tuple)):
                continue
            keep = [v for v in valid if v in chosen]
            if keep and len(keep) < len(valid):
                result[kind] = keep
        return result

    @staticmethod
    def selection_contains(kinds: list[str], variants: dict[str, list[str]], kind: str, variant: str) -> bool:
        """Passt eine Aufgabe (Typ, Unterkategorie) zur Auswahl?"""
        if kind not in kinds:
            return False
        chosen = variants.get(kind)
        return not chosen or variant in chosen

    # ---- Aufgaben
    def generate(self, topic_key: str, difficulty: str, kinds: list[str] | None = None,
                 variants: dict[str, list[str]] | None = None) -> Task:
        """Zufällige Aufgabe aus der Auswahl. ``variants``: gewählte Unterkategorien je Typ
        (fehlt ein Typ: alle). Nie zweimal hintereinander dieselbe Aufgabe."""
        topic = self.get(topic_key)
        pool = [k for k in (kinds or topic.default_kinds(difficulty)) if k in topic.kinds]
        if not pool:
            pool = topic.default_kinds(difficulty)
        chosen = self.clean_variants(topic, variants)
        choices = [k for k in pool if k != self._last_kind] or pool  # möglichst nicht zweimal derselbe Typ
        task: Task | None = None
        for _ in range(MAX_REPEAT_TRIES):
            kind = self.rng.choice(choices)
            options = chosen.get(kind)
            task = self._make(topic, kind, difficulty, self.rng.choice(options) if options else "")
            if _task_key(task) != self._last_key:
                break
        assert task is not None
        self._remember(task)
        return task

    def generate_kind(self, topic_key: str, kind: str, difficulty: str, variant: str = "") -> Task:
        topic = self.get(topic_key)
        task = self._make(topic, kind, difficulty, variant if variant in topic.kind_variants(kind) else "")
        self._remember(task)
        return task

    def generate_item(self, topic_key: str, kind: str, item: str, difficulty: str) -> Task | None:
        """Dieselbe Art Aufgabe noch einmal zu einem Lernstand-Eintrag (``None``, wenn das Thema das
        nicht kann). Die Unterkategorie bleibt die des Eintrags; ein Badge wird nicht gesetzt."""
        topic = TOPICS.get(topic_key)
        if topic is None or kind not in topic.kinds or not item:
            return None
        task = topic.make_item(kind, item, difficulty, self.rng)
        if task is None:
            return None
        task = self._finish(topic, task)
        self._remember(task)
        return task

    def _remember(self, task: Task) -> None:
        self._last_kind = task.kind
        self._last_key = _task_key(task)

    def _make(self, topic: Topic, kind: str, difficulty: str, variant: str) -> Task:
        # Themen ohne Unterkategorien bekommen weiter genau drei Argumente
        if topic.kind_variants(kind):
            task = topic.make(kind, difficulty, self.rng, variant)
        else:
            task = topic.make(kind, difficulty, self.rng)
        return self._finish(topic, task, variant)

    @staticmethod
    def _finish(topic: Topic, task: Task, variant: str = "") -> Task:
        """Thema und Anzeigenamen nachtragen, damit Themen das nicht selbst tun müssen."""
        task.topic = topic.key
        if not task.kind_label:
            task.kind_label = topic.kinds[task.kind][0]
        if variant:  # ausdrücklich gewählt -> Badge zeigt die Unterkategorie
            task.variant = variant
            task.variant_label = topic.variant_title(task.kind, variant)
        return task

    def topic_for(self, task: Task) -> Topic:
        try:
            return TOPICS[task.topic]
        except KeyError:
            raise ValueError(
                f"Aufgabe {task.kind!r} gehört zu unbekanntem Thema {task.topic!r} – "
                f"Aufgaben immer über registry.generate()/generate_kind() erzeugen."
            ) from None

    def solve(self, task: Task) -> Solution:
        return self.topic_for(task).solve(task)

    def verify(self, task: Task) -> bool:
        return self.topic_for(task).verify(task)


registry = _Registry()
