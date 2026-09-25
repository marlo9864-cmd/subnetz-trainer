"""Themen-Registry: alle verfügbaren Themen und der Zugriff darauf.

Neues Thema: Klasse in ``TOPICS`` eintragen (siehe topics/base.py).
"""
from __future__ import annotations

import random

from topics.base import Field, Solution, Task, Topic  # noqa: F401  (Re-Export)
from topics.subnetting import SubnettingTopic
from topics.zahlensysteme import ZahlensystemeTopic
from topics.ipv6 import IPv6Topic

TOPICS: dict[str, Topic] = {t.key: t for t in (SubnettingTopic(), ZahlensystemeTopic(), IPv6Topic())}
DEFAULT_TOPIC = "subnetting"


class _Registry:
    """Bequemer Zugriff auf Themen und ihre Aufgabentypen."""

    def __init__(self) -> None:
        self.rng = random.Random()
        self._last_kind: str | None = None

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

    # ---- Aufgaben
    def generate(self, topic_key: str, difficulty: str, kinds: list[str] | None = None) -> Task:
        topic = self.get(topic_key)
        pool = [k for k in (kinds or topic.default_kinds(difficulty)) if k in topic.kinds]
        if not pool:
            pool = topic.default_kinds(difficulty)
        choices = [k for k in pool if k != self._last_kind] or pool  # nicht zweimal derselbe Typ
        kind = self.rng.choice(choices)
        self._last_kind = kind
        return self._finish(topic, topic.make(kind, difficulty, self.rng))

    def generate_kind(self, topic_key: str, kind: str, difficulty: str) -> Task:
        self._last_kind = kind
        topic = self.get(topic_key)
        return self._finish(topic, topic.make(kind, difficulty, self.rng))

    @staticmethod
    def _finish(topic: Topic, task: Task) -> Task:
        """Thema und Anzeigename nachtragen, damit Themen das nicht selbst tun müssen."""
        task.topic = topic.key
        if not task.kind_label:
            task.kind_label = topic.kinds[task.kind][0]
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
