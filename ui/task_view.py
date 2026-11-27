"""Aufgabenkarte: Anzeige der Aufgabe, Eingabefelder, Auswertung. Wird von Üben und Prüfung genutzt.

Eingabe-Widgets werden bei Bedarf angelegt und danach wiederverwendet (nur umkonfiguriert bzw.
ein-/ausgeblendet) – das vermeidet ständiges Erzeugen und Löschen von Qt-Objekten.
Beliebig viele Felder und Zusatzangaben sind möglich; ein Ja/Nein-Feld (kind 'bool') muss das
einzige Feld der Aufgabe sein und bringt seine Auswahltexte über Field.choices mit.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent, QObject, Qt, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from config import config
from generator import DIFFICULTIES
from solver import check_field
from taskmodel import Task
from ui.widgets import Badge, BitWidget, Card, IPLineEdit, IconLabel, fade_in, label, make_button, set_state

FIELDS_PER_ROW = 3


class TaskView(Card):
    submitted = Signal()
    hint_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, padding=28)
        self.body.setSpacing(18)
        self.task: Task | None = None
        self.fields: dict[str, IPLineEdit] = {}
        self._locked = False

        # Kopfzeile: Typ-Badge, Schwierigkeit, rechter Platzhalter
        top = QHBoxLayout()
        top.setSpacing(8)
        self.kind_badge = Badge("Aufgabe")
        self.diff_badge = Badge("", "neutral")
        top.addWidget(self.kind_badge)
        top.addWidget(self.diff_badge)
        top.addStretch()
        self.top_right = QHBoxLayout()
        self.top_right.setSpacing(8)
        top.addLayout(self.top_right)
        self.body.addLayout(top)

        # Frage
        self.question_lbl = label("", "Question", wrap=True)
        self.body.addWidget(self.question_lbl)

        # Große Anzeige
        self.display_lbl = label("", "MonoBig")
        self.display_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.display_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body.addWidget(self.display_lbl)

        # Zusatzangaben (Slots werden bei Bedarf ergänzt)
        self.given_box = QWidget()
        self.given_lay = QHBoxLayout(self.given_box)
        self.given_lay.setContentsMargins(0, 0, 0, 0)
        self.given_lay.setSpacing(28)
        self.given_lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.given_slots: list[tuple[QWidget, QLabel, QLabel]] = []
        self.body.addWidget(self.given_box)

        # Bit-Darstellung (zwei Zeilen für „Gleiches Subnetz?“)
        self.bits = BitWidget()
        self.body.addWidget(self.bits, 0, Qt.AlignmentFlag.AlignCenter)
        self.bits2 = BitWidget()
        self.body.addWidget(self.bits2, 0, Qt.AlignmentFlag.AlignCenter)

        # Hinweis
        self.hint_box = QWidget()
        hint_lay = QHBoxLayout(self.hint_box)
        hint_lay.setContentsMargins(0, 0, 0, 0)
        hint_lay.setSpacing(10)
        hint_lay.addWidget(IconLabel("lightbulb", 18, "warning"), 0, Qt.AlignmentFlag.AlignTop)
        self.hint_lbl = label("", None, wrap=True)  # kein #Muted, sonst überdeckt es die Warnfarbe
        self.hint_lbl.setProperty("state", "warn")
        hint_lay.addWidget(self.hint_lbl, 1)
        self.hint_box.setVisible(False)
        self.body.addWidget(self.hint_box)

        # Eingabefelder (Slots bei Bedarf) + Auswahlknöpfe für bool-Felder
        self.fields_box = QWidget()
        self.fields_lay = QGridLayout(self.fields_box)
        self.fields_lay.setContentsMargins(0, 4, 0, 0)
        self.fields_lay.setHorizontalSpacing(16)
        self.fields_lay.setVerticalSpacing(6)
        self.field_slots: list[tuple[QLabel, IPLineEdit]] = []

        self.choice_box = QWidget()
        self.choice_lay = QGridLayout(self.choice_box)  # bis 3 Knöpfe je Reihe, zentriert
        self.choice_lay.setContentsMargins(0, 0, 0, 0)
        self.choice_lay.setHorizontalSpacing(12)
        self.choice_lay.setVerticalSpacing(10)
        self.choice_group = QButtonGroup(self)
        self.choice_group.setExclusive(True)
        self.choice_group.buttonClicked.connect(self._choice_clicked)
        self.choice_buttons: dict[str, QPushButton] = {}  # Wert -> Button (nur die aktuell sichtbaren)
        self._choice_slots: list[QPushButton] = []
        self.choice_key = ""  # Feldschlüssel des aktuellen bool-Feldes
        self.body.addWidget(self.fields_box)
        self.body.addWidget(self.choice_box)

        # Feedback
        self.feedback_lbl = label("", "Feedback")
        self.feedback_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.feedback_lbl.setVisible(False)
        self.body.addWidget(self.feedback_lbl)

        # Aktionen (werden von der Seite befüllt)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(10)
        self.body.addLayout(self.actions)

    # ------------------------------------------------------------------ Slots
    def _ensure_given_slots(self, count: int) -> None:
        while len(self.given_slots) < count:
            slot = QWidget()
            col = QVBoxLayout(slot)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(2)
            key_lbl = label("", "Faint")
            val_lbl = label("", "Mono")
            col.addWidget(key_lbl, 0, Qt.AlignmentFlag.AlignCenter)
            col.addWidget(val_lbl, 0, Qt.AlignmentFlag.AlignCenter)
            self.given_lay.addWidget(slot)
            self.given_slots.append((slot, key_lbl, val_lbl))

    def _ensure_field_slots(self, count: int) -> None:
        while len(self.field_slots) < count:
            i = len(self.field_slots)
            lbl = label("", "FieldLabel")
            edit = IPLineEdit("int")
            edit.installEventFilter(self)
            # nur Eingaben des Nutzers (nicht setText) nehmen die Grün/Rot-Markierung weg
            edit.textEdited.connect(lambda _text, e=edit: self._field_edited(e))
            # kein returnPressed: QLineEdit reicht Enter ohnehin an keyPressEvent weiter,
            # ein zweiter Pfad würde die Auswertung doppelt auslösen
            row, col = divmod(i, FIELDS_PER_ROW)
            self.fields_lay.addWidget(lbl, row * 2, col)
            self.fields_lay.addWidget(edit, row * 2 + 1, col)
            self.field_slots.append((lbl, edit))

    def _ensure_choice_slots(self, count: int) -> None:
        while len(self._choice_slots) < count:
            btn = make_button("", "choice")
            btn.setCheckable(True)
            self.choice_group.addButton(btn)
            self._choice_slots.append(btn)

    def _arrange_choices(self, count: int) -> None:
        """Sichtbare Knöpfe in Reihen zu höchstens drei anordnen (fünf Typen -> 3 + 2)."""
        per_row = min(3, max(1, count))
        for btn in self._choice_slots:
            self.choice_lay.removeWidget(btn)
        for i in range(count):
            row, col = divmod(i, per_row)
            self.choice_lay.addWidget(self._choice_slots[i], row, col + 1)
        for c in range(1, 4):
            self.choice_lay.setColumnStretch(c, 0)
        self.choice_lay.setColumnStretch(0, 1)
        self.choice_lay.setColumnStretch(per_row + 1, 1)

    # ------------------------------------------------------------------
    @property
    def is_choice(self) -> bool:
        return bool(self.task) and self.task.fields[0].kind in ("bool", "choice")

    def set_task(self, task: Task, animate: bool = True) -> None:
        self.task = task
        self._locked = False
        self.reset_colors()
        self.kind_badge.setText(task.badge_text)  # mit gewählter Unterkategorie
        self.diff_badge.setText(DIFFICULTIES.get(task.difficulty, task.difficulty))
        self.question_lbl.setText(task.question)
        self.display_lbl.setText(task.display)
        # lange Anzeigen (z. B. ausgeschriebene IPv6-Adressen) kleiner setzen
        # ("size" wäre eine eingebaute QWidget-Property und ließe sich nicht setzen)
        size = "" if len(task.display) <= 28 else ("small" if len(task.display) <= 42 else "tiny")
        if self.display_lbl.property("textsize") != size:
            self.display_lbl.setProperty("textsize", size)
            self.display_lbl.style().unpolish(self.display_lbl)
            self.display_lbl.style().polish(self.display_lbl)
        self.hint_box.setVisible(False)
        self.feedback_lbl.setVisible(False)
        self.feedback_lbl.setText("")

        # Zusatzangaben
        self._ensure_given_slots(len(task.given))
        for i, (slot, key_lbl, val_lbl) in enumerate(self.given_slots):
            if i < len(task.given):
                key_lbl.setText(task.given[i][0])
                val_lbl.setText(task.given[i][1])
                slot.setVisible(True)
            else:
                slot.setVisible(False)
        self.given_box.setVisible(bool(task.given))

        # Bits
        show_bits = task.show_bits and config.show_bits
        self.bits.setVisible(show_bits)
        self.bits2.setVisible(show_bits and task.ip2 is not None)
        if show_bits:
            self.bits.set_value(task.ip, task.prefix)
            if task.ip2 is not None:
                self.bits2.set_value(task.ip2, task.prefix)

        # Felder
        self.fields.clear()
        self.choice_buttons.clear()
        self.choice_key = ""
        self._uncheck_choices()
        if self.is_choice:
            fld = task.fields[0]
            self.choice_key = fld.key
            self._ensure_choice_slots(len(fld.choices))
            self._arrange_choices(len(fld.choices))
            for i, btn in enumerate(self._choice_slots):
                if i < len(fld.choices):
                    value, text = fld.choices[i]
                    btn.setText(text)
                    btn.setProperty("value", value)
                    set_state(btn, "")
                    btn.setEnabled(True)
                    btn.setVisible(True)
                    self.choice_buttons[value] = btn
                else:
                    btn.setVisible(False)
            self.fields_box.setVisible(False)
            self.choice_box.setVisible(True)
        else:
            self.choice_box.setVisible(False)
            self.fields_box.setVisible(True)
            self._ensure_field_slots(len(task.fields))
            for i, (lbl, edit) in enumerate(self.field_slots):
                if i < len(task.fields):
                    fld = task.fields[i]
                    lbl.setText(fld.label)
                    edit.set_kind(fld.kind, fld.placeholder)
                    edit.clear()
                    edit.setReadOnly(False)
                    set_state(edit, "")
                    lbl.setVisible(True)
                    edit.setVisible(True)
                    self.fields[fld.key] = edit
                else:
                    lbl.setVisible(False)
                    edit.setVisible(False)
            visible_cols = min(len(task.fields), FIELDS_PER_ROW)
            for c in range(FIELDS_PER_ROW):
                self.fields_lay.setColumnStretch(c, 1 if c < visible_cols else 0)

        if animate:
            fade_in(self, 260)
        self.focus_first()

    # ------------------------------------------------------------------
    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        if event.type() == QEvent.Type.KeyPress and isinstance(obj, QLineEdit):
            if event.key() == Qt.Key.Key_H and event.modifiers() in (
                Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier
            ):
                self.hint_requested.emit()
                return True
        return super().eventFilter(obj, event)

    def keyPressEvent(self, event) -> None:  # noqa: N802
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            # Einziger Enter-Pfad: Eingabefelder und nicht-Default-Buttons reichen das Ereignis
            # hierher weiter (auch nach einer falschen Antwort: Enter prüft erneut); nur der
            # Default-Button („Nächste Aufgabe“ nach dem Lösen) klickt sich selbst.
            event.accept()
            self.submitted.emit()
            return
        if event.key() == Qt.Key.Key_H:
            self.hint_requested.emit()
            return
        super().keyPressEvent(event)

    def focus_first(self) -> None:
        if self.is_choice and self.choice_buttons:
            next(iter(self.choice_buttons.values())).setFocus()
        elif self.fields:
            next(iter(self.fields.values())).setFocus()

    def focus_first_wrong(self) -> None:
        """Fokus auf das erste rot markierte Feld; sein Inhalt wird markiert, damit man direkt
        überschreiben kann (gelöscht wird nichts)."""
        widgets = self.choice_buttons if self.is_choice else self.fields
        for widget in widgets.values():
            if widget.property("state") == "bad":
                widget.setFocus()
                if isinstance(widget, QLineEdit):
                    widget.selectAll()
                return
        self.focus_first()

    def show_hint(self) -> None:
        if self.task:
            self.hint_lbl.setText(self.task.hint)
            self.hint_box.setVisible(True)

    # ------------------------------------------------------------------
    def answers(self) -> dict[str, str]:
        if self.is_choice:
            btn = self.choice_group.checkedButton()
            return {self.choice_key: btn.property("value") if btn else ""}
        return {key: edit.text() for key, edit in self.fields.items()}

    def all_filled(self) -> bool:
        return all(v.strip() for v in self.answers().values())

    def _uncheck_choices(self) -> None:
        self.choice_group.setExclusive(False)
        for btn in self._choice_slots:
            btn.setChecked(False)
        self.choice_group.setExclusive(True)

    def evaluate(self, flash: bool = True, mark: bool = True) -> tuple[bool, dict[str, bool]]:
        """Prüft alle Felder und gibt (alles richtig, pro Feld) zurück.

        mark=False: keine Grün/Rot-Färbung (Prüfungsmodus – Auswertung erst am Ende).
        Bei Auswahl-Aufgaben wird nur die gewählte Option gefärbt und bleibt gewählt; die
        richtige Option zeigt erst „Lösung zeigen“ (:meth:`reveal`).
        """
        assert self.task is not None
        results: dict[str, bool] = {}
        given = self.answers()
        for fld in self.task.fields:
            ok = check_field(fld, given.get(fld.key, ""))
            results[fld.key] = ok
            if not mark:
                continue
            if fld.kind in ("bool", "choice"):
                chosen = given.get(fld.key, "")
                for value, btn in self.choice_buttons.items():
                    set_state(btn, ("ok" if ok else "bad") if value == chosen else "")
            else:
                set_state(self.fields[fld.key], "ok" if ok else "bad")
        all_ok = all(results.values())
        if flash:
            self.flash(all_ok)
        return all_ok, results

    def marks(self) -> dict[str, str]:
        """Aktuelle Grün/Rot-Markierung je Feld bzw. je Auswahlknopf (für den Verlauf)."""
        widgets = self.choice_buttons if self.is_choice else self.fields
        return {key: w.property("state") for key, w in widgets.items() if w.property("state")}

    def restore_marks(self, marks: dict[str, str]) -> None:
        """Gespeicherte Markierung genau so wiederherstellen (ohne neu auszuwerten)."""
        widgets = self.choice_buttons if self.is_choice else self.fields
        for key, widget in widgets.items():
            set_state(widget, marks.get(key, ""))

    def _field_edited(self, edit: IPLineEdit) -> None:
        if edit.property("state"):
            set_state(edit, "")

    def _choice_clicked(self, btn: QPushButton) -> None:
        """Andere Option gewählt: die alte Markierung verschwindet."""
        if self._locked:
            return
        for other in self.choice_buttons.values():
            if other is not btn and other.property("state"):
                set_state(other, "")

    def show_feedback(self, text: str, ok: bool | None) -> None:
        self.feedback_lbl.setText(text)
        set_state(self.feedback_lbl, "ok" if ok else ("bad" if ok is False else "accent"))
        self.feedback_lbl.setVisible(True)

    def reveal(self) -> None:
        """Zeigt die Lösung: falsche oder leere Felder bekommen die richtige Antwort, alles wird grün.

        Bei Auswahl-Aufgaben wird die richtige Option grün, eine falsche Wahl bleibt rot.
        """
        assert self.task is not None
        given = self.answers()
        for fld in self.task.fields:
            if fld.kind in ("bool", "choice"):
                chosen = given.get(fld.key, "")
                for value, btn in self.choice_buttons.items():
                    set_state(btn, "ok" if value == fld.expected else ("bad" if value == chosen else ""))
                continue
            edit = self.fields[fld.key]
            if not check_field(fld, edit.text()):
                edit.setText(fld.expected)
            set_state(edit, "ok")
        self.set_locked(True)

    def set_locked(self, locked: bool) -> None:
        self._locked = locked
        for edit in self.fields.values():
            edit.setReadOnly(locked)
        for btn in self.choice_buttons.values():
            btn.setEnabled(not locked)

    @property
    def locked(self) -> bool:
        return self._locked
