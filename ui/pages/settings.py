"""Einstellungen: Darstellung, Thema und Aufgabentypen, Prüfung, Daten."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QMessageBox,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from config import config
from generator import DIFFICULTIES
from stats import Stats
from theme import theme
from topics import registry
from ui.pages.base import BasePage
from ui.widgets import Card, IconLabel, Segmented, ToggleSwitch, divider, label, make_button


def _card(title: str, icon_name: str, subtitle: str = "") -> Card:
    card = Card()
    card.body.setSpacing(16)
    head = QHBoxLayout()
    head.setSpacing(10)
    head.addWidget(IconLabel(icon_name, 20, "accent"))
    col = QVBoxLayout()
    col.setSpacing(2)
    col.addWidget(label(title, "CardTitle"))
    if subtitle:
        col.addWidget(label(subtitle, "Faint", wrap=True))
    head.addLayout(col, 1)  # Titel/Untertitel bekommen die volle Breite
    card.body.addLayout(head)
    return card


def _row(text: str, widget: QWidget, hint: str = "") -> QWidget:
    row = QWidget()
    lay = QHBoxLayout(row)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(16)
    col = QVBoxLayout()
    col.setSpacing(2)
    col.addWidget(label(text, None, wrap=True))
    row.hint_lbl = label(hint, "Faint", wrap=True) if hint else None  # type: ignore[attr-defined]
    if row.hint_lbl is not None:
        col.addWidget(row.hint_lbl)
    lay.addLayout(col, 1)
    lay.addWidget(widget, 0, Qt.AlignmentFlag.AlignVCenter)
    return row


class SettingsPage(BasePage):
    stats_reset = Signal()

    def __init__(self, stats: Stats) -> None:
        super().__init__("Einstellungen", "Passe Darstellung, Thema, Schwierigkeit und Prüfungsmodus an.")
        self.stats = stats
        self._syncing = False

        # ---- Darstellung
        card = _card("Darstellung", "eye")
        self.theme_toggle = ToggleSwitch(icon_on="moon", icon_off="sun")
        self.theme_toggle.setChecked(config.dark)
        self.theme_toggle.toggled.connect(self._toggle_theme)
        card.body.addWidget(_row("Dunkles Design", self.theme_toggle, "Auch über den Schalter oben rechts umschaltbar."))
        card.body.addWidget(divider())
        self.anim_toggle = ToggleSwitch()
        self.anim_toggle.setChecked(config.animations)
        self.anim_toggle.toggled.connect(lambda v: setattr(config, "animations", v))
        card.body.addWidget(_row("Animationen", self.anim_toggle, "Einblenden, Aufleuchten, Fortschrittsbalken."))
        card.body.addWidget(divider())
        self.bits_toggle = ToggleSwitch()
        self.bits_toggle.setChecked(config.show_bits)
        self.bits_toggle.toggled.connect(lambda v: setattr(config, "show_bits", v))
        card.body.addWidget(_row("Bit-Darstellung in der Aufgabe", self.bits_toggle, "Zeigt die IP binär mit farbigen Netz- und Hostbits an (Subnetting)."))
        self.add(card)

        # ---- Thema & Aufgabentypen
        card = _card("Was möchtest du üben?", "uebung",
                     "Thema und Aufgabentypen gelten für Üben und Prüfung. Das Thema lässt sich auch direkt auf der Übungsseite wechseln.")
        self.topic_switch = Segmented([(t.key, t.short, t.icon) for t in registry.all()])
        self.topic_switch.changed.connect(self._topic_selected)
        card.body.addWidget(_row("Thema", self.topic_switch))
        card.body.addWidget(divider())

        self.diff_combo = QComboBox()
        for key, text in DIFFICULTIES.items():
            self.diff_combo.addItem(text, key)
        self.diff_combo.setCurrentIndex(list(DIFFICULTIES).index(config.difficulty))
        self.diff_combo.setMinimumWidth(180)
        self.diff_combo.currentIndexChanged.connect(self._difficulty_changed)
        self.diff_row = _row("Schwierigkeit", self.diff_combo, registry.get(config.topic).difficulty_help)
        self.diff_help_lbl = self.diff_row.hint_lbl
        card.body.addWidget(self.diff_row)
        card.body.addWidget(divider())

        card.body.addWidget(label("AUFGABENTYPEN", "SectionLabel"))
        self.kind_stack = QStackedWidget()
        self.kind_boxes: dict[str, dict[str, QCheckBox]] = {}
        for topic in registry.all():
            page = QWidget()
            grid = QGridLayout(page)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(24)
            grid.setVerticalSpacing(4)
            boxes: dict[str, QCheckBox] = {}
            active = set(config.kinds_for(topic.key))
            for i, (key, (title, desc)) in enumerate(topic.kinds.items()):
                box = QCheckBox(f"{title}  –  {desc}")
                box.setChecked(key in active)
                box.toggled.connect(lambda _c, t=topic.key: self._kinds_changed(t))
                boxes[key] = box
                grid.addWidget(box, i, 0)  # eine Spalte: lange Beschreibungen passen auch in schmale Fenster
            self.kind_boxes[topic.key] = boxes
            self.kind_stack.addWidget(page)
        card.body.addWidget(self.kind_stack)
        row = QHBoxLayout()
        self.kinds_hint = label("", "Faint")
        row.addWidget(self.kinds_hint)
        row.addStretch()
        btn_default = make_button("Standard für Schwierigkeit", "ghost", "refresh")
        btn_default.clicked.connect(self._reset_kinds)
        row.addWidget(btn_default)
        card.body.addLayout(row)
        card.body.addWidget(divider())
        self.auto_toggle = ToggleSwitch()
        self.auto_toggle.setChecked(config.auto_next)
        self.auto_toggle.toggled.connect(lambda v: setattr(config, "auto_next", v))
        card.body.addWidget(_row("Nach richtiger Antwort automatisch weiter", self.auto_toggle, "Sonst per Enter oder „Nächste Aufgabe“."))
        self.add(card)

        # ---- Prüfung
        card = _card("Prüfungsmodus", "pruefung")
        self.count_spin = QSpinBox()
        self.count_spin.setRange(5, 50)
        self.count_spin.setSingleStep(5)
        self.count_spin.setValue(config.exam_count)
        self.count_spin.setMinimumWidth(120)
        self.count_spin.valueChanged.connect(lambda v: setattr(config, "exam_count", v))
        card.body.addWidget(_row("Anzahl Aufgaben", self.count_spin))
        card.body.addWidget(divider())
        self.time_spin = QSpinBox()
        self.time_spin.setRange(0, 120)
        self.time_spin.setSpecialValueText("kein Limit")
        self.time_spin.setSuffix(" min")
        self.time_spin.setValue(config.exam_minutes)
        self.time_spin.setMinimumWidth(120)
        self.time_spin.valueChanged.connect(lambda v: setattr(config, "exam_minutes", v))
        card.body.addWidget(_row("Zeitlimit", self.time_spin, "0 = ohne Zeitlimit."))
        self.add(card)

        # ---- Daten
        card = _card("Daten", "statistik")
        mode = ("Portabler Modus – alles liegt im Ordner „daten“ neben der App und wandert mit (z. B. USB-Stick)."
                if config.portable else
                "Normaler Modus – Daten liegen im Benutzerprofil dieses PCs. Für einen portablen Betrieb eine leere "
                "Datei „portable.txt“ neben die App legen.")
        card.body.addWidget(label(mode, "Muted", wrap=True))
        path_lbl = label(f"Statistik: <span style=\"font-family:'JetBrains Mono'\">{self.stats.path}</span><br>"
                         f"Einstellungen: <span style=\"font-family:'JetBrains Mono'\">{config.settings_location}</span>", "Faint", wrap=True)
        path_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        card.body.addWidget(path_lbl)
        row = QHBoxLayout()
        row.addStretch()
        btn_reset = make_button("Statistik zurücksetzen", "danger", "trash")
        btn_reset.clicked.connect(self._reset_stats)
        row.addWidget(btn_reset)
        card.body.addLayout(row)
        self.add(card)

        # ---- Tastatur
        card = _card("Tastaturbedienung", "keyboard")
        keys = [("Enter", "Antwort prüfen bzw. nächste Aufgabe"), ("Tab", "Zum nächsten Eingabefeld"),
                ("H", "Hinweis anzeigen (im Übungsmodus)"), ("Alt + ← / Alt + →", "Vorige / nächste Aufgabe (Üben)"),
                ("Strg + 1 … 5", "Seite wechseln"), ("Strg + D", "Dunkel/Hell umschalten")]
        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(8)
        for i, (k, d) in enumerate(keys):
            key_lbl = label(k, "Mono")
            key_lbl.setProperty("state", "accent")
            grid.addWidget(key_lbl, i, 0)
            grid.addWidget(label(d, "Muted"), i, 1)
        grid.setColumnStretch(1, 1)
        card.body.addLayout(grid)
        self.add(card)
        self.add_stretch()

        self._apply_topic()
        theme.changed.connect(self._sync_theme_toggle)

    # ------------------------------------------------------------------
    def _toggle_theme(self, dark: bool) -> None:
        if self._syncing:
            return
        config.dark = dark
        theme.apply(dark)

    def _sync_theme_toggle(self, palette) -> None:
        self._syncing = True
        self.theme_toggle.setChecked(palette.is_dark)
        self._syncing = False

    # ---- Thema / Typen
    def _sync_boxes(self) -> None:
        """Häkchen ALLER Themen aus der Konfiguration übernehmen (z. B. nach Schwierigkeitswechsel)."""
        self._syncing = True
        for topic in registry.all():
            active = set(config.kinds_for(topic.key))
            for key, box in self.kind_boxes[topic.key].items():
                box.setChecked(key in active)
        self._syncing = False

    def _apply_topic(self) -> None:
        topic = registry.get(config.topic)
        self.topic_switch.set_current(topic.key)
        self.kind_stack.setCurrentIndex(registry.keys().index(topic.key))
        self.diff_help_lbl.setText(topic.difficulty_help)
        self._sync_boxes()
        self._update_kinds_hint()

    def _topic_selected(self, key: str) -> None:
        config.topic = key
        self._apply_topic()

    def _difficulty_changed(self, index: int) -> None:
        config.difficulty = self.diff_combo.itemData(index)
        # neue Schwierigkeit -> Standardauswahl für alle Themen, Häkchen überall nachziehen
        for topic in registry.all():
            config.reset_kinds(topic.key)
        self._sync_boxes()
        self._update_kinds_hint()

    def _reset_kinds(self) -> None:
        config.reset_kinds(config.topic)
        self._sync_boxes()
        self._update_kinds_hint()

    def _kinds_changed(self, topic_key: str) -> None:
        if self._syncing:
            return
        boxes = self.kind_boxes[topic_key]
        selected = [k for k, b in boxes.items() if b.isChecked()]
        if not selected:
            # mindestens ein Typ muss aktiv bleiben
            first = next(iter(boxes))
            self._syncing = True
            boxes[first].setChecked(True)
            self._syncing = False
            selected = [first]
        config.set_kinds(topic_key, selected)
        self._update_kinds_hint()

    def _update_kinds_hint(self) -> None:
        topic = registry.get(config.topic)
        boxes = self.kind_boxes[topic.key]
        n = sum(1 for b in boxes.values() if b.isChecked())
        self.kinds_hint.setText(f"{n} von {len(boxes)} Aufgabentypen aktiv ({topic.title})")

    def on_show(self) -> None:
        self._apply_topic()
        if self.diff_combo.currentData() != config.difficulty:
            self.diff_combo.setCurrentIndex(list(DIFFICULTIES).index(config.difficulty))

    def _reset_stats(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Statistik zurücksetzen")
        box.setText("Alle gespeicherten Versuche und Prüfungen werden gelöscht. Fortfahren?")
        box.setIcon(QMessageBox.Icon.Warning)
        yes = box.addButton("Zurücksetzen", QMessageBox.ButtonRole.DestructiveRole)
        box.addButton("Abbrechen", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            self.stats.reset()
            self.stats_reset.emit()
