"""Benutzereinstellungen (QSettings) – Theme, Thema, Schwierigkeit, Aufgabentypen je Thema, Prüfung.

Aufgabenauswahl je Thema: ``kinds/<thema>`` (Liste der Typen), ``variants/<thema>`` (JSON-Text
``{typ: [unterkategorie, …]}``; fehlt ein Typ: alle Unterkategorien) und ``focus/<thema>`` (JSON-Text
für „Nur diesen Typ üben“ samt der Auswahl davor). Fehlen die Schlüssel (alte Einstellungen), gilt die
Standardauswahl der Schwierigkeit.
"""
from __future__ import annotations

import json
import os

from PySide6.QtCore import QObject, QSettings, Signal

from resources import APP_NAME, APP_ORG, portable_dir
from topics import DEFAULT_TOPIC, registry

DIFFICULTY_KEYS = ("leicht", "mittel", "schwer")


class Config(QObject):
    changed = Signal()

    def __init__(self) -> None:
        super().__init__()
        folder = portable_dir()
        if folder:
            # portabler Modus: Einstellungen als INI-Datei neben der App
            self.portable = True
            self.settings_location = os.path.join(folder, "settings.ini")
            self._s = QSettings(self.settings_location, QSettings.Format.IniFormat)
        else:
            self.portable = False
            self.settings_location = f"Registry: HKCU\\Software\\{APP_ORG}\\{APP_NAME}"
            self._s = QSettings(APP_ORG, APP_NAME)

    # ---- Theme
    @property
    def dark(self) -> bool:
        return self._s.value("dark", True, type=bool)

    @dark.setter
    def dark(self, value: bool) -> None:
        self._s.setValue("dark", bool(value))
        self.changed.emit()

    # ---- Thema (was geübt wird)
    @property
    def topic(self) -> str:
        value = self._s.value("topic", DEFAULT_TOPIC, type=str)
        return value if value in registry.keys() else DEFAULT_TOPIC

    @topic.setter
    def topic(self, value: str) -> None:
        if value in registry.keys():
            self._s.setValue("topic", value)
            self.changed.emit()

    # ---- Schwierigkeit
    @property
    def difficulty(self) -> str:
        value = self._s.value("difficulty", "mittel", type=str)
        return value if value in DIFFICULTY_KEYS else "mittel"

    @difficulty.setter
    def difficulty(self, value: str) -> None:
        self._s.setValue("difficulty", value)
        self.changed.emit()

    # ---- Aufgabentypen je Thema
    def kinds_for(self, topic: str) -> list[str]:
        t = registry.get(topic)
        stored = self._s.value(f"kinds/{t.key}", None)
        if not stored:
            return t.default_kinds(self.difficulty)
        if isinstance(stored, str):
            stored = [stored]
        result = [k for k in stored if k in t.kinds]
        return result or t.default_kinds(self.difficulty)

    def set_kinds(self, topic: str, kinds: list[str]) -> None:
        t = registry.get(topic)
        self._s.setValue(f"kinds/{t.key}", [k for k in kinds if k in t.kinds])
        self.changed.emit()

    def reset_kinds(self, topic: str) -> None:
        """Zurück auf die Standardauswahl der aktuellen Schwierigkeit."""
        self._s.remove(f"kinds/{registry.get(topic).key}")
        self.changed.emit()

    @property
    def kinds(self) -> list[str]:
        """Aufgabentypen des aktuellen Themas."""
        return self.kinds_for(self.topic)

    @kinds.setter
    def kinds(self, value: list[str]) -> None:
        self.set_kinds(self.topic, list(value))

    def _stored_kinds(self, topic: str) -> list[str]:
        """Selbst gewählte Typen ([] = Standard der Schwierigkeit)."""
        t = registry.get(topic)
        stored = self._s.value(f"kinds/{t.key}", None)
        if isinstance(stored, str):
            stored = [stored]
        return [k for k in stored or [] if k in t.kinds]

    def _json(self, key: str, default):
        try:
            raw = self._s.value(key, "", type=str)
        except (TypeError, ValueError):
            return default
        if not raw:
            return default
        try:
            return json.loads(raw)
        except ValueError:
            return default

    # ---- Unterkategorien je Thema
    def variants_for(self, topic: str) -> dict[str, list[str]]:
        """Gewählte Unterkategorien je Typ; fehlt ein Typ, gelten alle seine Unterkategorien."""
        t = registry.get(topic)
        return registry.clean_variants(t, self._json(f"variants/{t.key}", {}))

    def set_variants(self, topic: str, variants: dict[str, list[str]]) -> None:
        t = registry.get(topic)
        clean = registry.clean_variants(t, variants)
        if clean:
            self._s.setValue(f"variants/{t.key}", json.dumps(clean))
        else:
            self._s.remove(f"variants/{t.key}")
        self.changed.emit()

    @property
    def variants(self) -> dict[str, list[str]]:
        """Unterkategorien des aktuellen Themas."""
        return self.variants_for(self.topic)

    def reset_selection(self, topic: str) -> None:
        """Typen, Unterkategorien und Fokus zurück auf den Standard der Schwierigkeit."""
        t = registry.get(topic)
        self._s.remove(f"focus/{t.key}")
        self._s.remove(f"variants/{t.key}")
        self.reset_kinds(t.key)

    # ---- Fokus („Nur diesen Typ üben“, „Schwächen üben“): Einträge [Typ, Unterkategorie]
    @staticmethod
    def _clean_entries(t, entries) -> list[list[str]]:
        result: list[list[str]] = []
        if not isinstance(entries, list):
            return result
        for entry in entries:
            if isinstance(entry, (list, tuple)) and len(entry) == 2 and entry[0] in t.kinds:
                variant = entry[1] if isinstance(entry[1], str) and entry[1] in t.kind_variants(entry[0]) else ""
                if [entry[0], variant] not in result:
                    result.append([entry[0], variant])
        return result

    @staticmethod
    def _selection_of(t, entries: list[list[str]]) -> tuple[list[str], dict[str, list[str]]]:
        """Typen und Unterkategorien, die zu den Fokus-Einträgen gehören ("" = ganzer Typ)."""
        kinds = [k for k in t.kinds if any(e[0] == k for e in entries)]
        variants = {}
        for kind in kinds:
            chosen = [e[1] for e in entries if e[0] == kind]
            if "" not in chosen:
                variants[kind] = chosen
        return kinds, registry.clean_variants(t, variants)

    def focus_for(self, topic: str) -> dict | None:
        t = registry.get(topic)
        data = self._json(f"focus/{t.key}", None)
        if not isinstance(data, dict):
            return None
        entries = data.get("entries")
        if entries is None and "kind" in data:  # einzelner Eintrag
            entries = [[data.get("kind"), data.get("variant") or ""]]
        clean = self._clean_entries(t, entries)
        return {**data, "entries": clean} if clean else None

    def focus_active(self, topic: str) -> dict | None:
        """Gespeicherter Fokus, solange die Auswahl noch genau darauf steht – sonst None."""
        t = registry.get(topic)
        data = self.focus_for(t.key)
        if not data:
            return None
        kinds, variants = self._selection_of(t, data["entries"])
        if self._stored_kinds(t.key) == kinds and self.variants_for(t.key) == variants:
            return data
        return None

    def set_focus(self, topic: str, kind: str, variant: str = "") -> None:
        """Nur noch diesen Typ (und diese Unterkategorie) üben; die Auswahl davor wird gemerkt."""
        self.set_focus_entries(topic, [[kind, variant]])

    def set_focus_entries(self, topic: str, entries: list, label: str = "") -> None:
        """Auswahl auf diese Einträge [Typ, Unterkategorie] setzen (z. B. die drei größten Schwächen)."""
        t = registry.get(topic)
        clean = self._clean_entries(t, entries)
        if not clean:
            return
        active = self.focus_active(t.key)
        if active:  # schon im Fokus: die Auswahl von VOR dem ersten Fokus behalten
            prev_kinds, prev_variants = active.get("prev_kinds") or [], active.get("prev_variants") or {}
        else:
            prev_kinds, prev_variants = self._stored_kinds(t.key), self.variants_for(t.key)
        self._s.setValue(f"focus/{t.key}", json.dumps(
            {"entries": clean, "label": label, "prev_kinds": prev_kinds, "prev_variants": prev_variants}))
        kinds, variants = self._selection_of(t, clean)
        self.set_kinds(t.key, kinds)
        self.set_variants(t.key, variants)

    def clear_focus(self, topic: str, restore: bool = True) -> None:
        """Fokus beenden; mit restore=True gilt wieder die Auswahl von davor."""
        t = registry.get(topic)
        data = self.focus_for(t.key)
        self._s.remove(f"focus/{t.key}")
        if restore and data:
            prev = [k for k in data.get("prev_kinds") or [] if k in t.kinds]
            if prev:
                self.set_kinds(t.key, prev)
            else:
                self.reset_kinds(t.key)
            self.set_variants(t.key, data.get("prev_variants") or {})
        self.changed.emit()

    # ---- Prüfung
    @property
    def exam_count(self) -> int:
        return int(self._s.value("exam_count", 10, type=int))

    @exam_count.setter
    def exam_count(self, value: int) -> None:
        self._s.setValue("exam_count", int(value))
        self.changed.emit()

    @property
    def exam_minutes(self) -> int:
        """0 = kein Zeitlimit."""
        return int(self._s.value("exam_minutes", 10, type=int))

    @exam_minutes.setter
    def exam_minutes(self, value: int) -> None:
        self._s.setValue("exam_minutes", int(value))
        self.changed.emit()

    # ---- Anzeige
    @property
    def show_bits(self) -> bool:
        return self._s.value("show_bits", True, type=bool)

    @show_bits.setter
    def show_bits(self, value: bool) -> None:
        self._s.setValue("show_bits", bool(value))
        self.changed.emit()

    @property
    def auto_next(self) -> bool:
        """Nach richtiger Antwort automatisch zur nächsten Aufgabe."""
        return self._s.value("auto_next", False, type=bool)

    @auto_next.setter
    def auto_next(self, value: bool) -> None:
        self._s.setValue("auto_next", bool(value))
        self.changed.emit()

    @property
    def animations(self) -> bool:
        return self._s.value("animations", True, type=bool)

    @animations.setter
    def animations(self, value: bool) -> None:
        self._s.setValue("animations", bool(value))
        self.changed.emit()


config = Config()
