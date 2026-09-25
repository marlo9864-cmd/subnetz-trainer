"""Benutzereinstellungen (QSettings) – Theme, Thema, Schwierigkeit, Aufgabentypen je Thema, Prüfung."""
from __future__ import annotations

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
